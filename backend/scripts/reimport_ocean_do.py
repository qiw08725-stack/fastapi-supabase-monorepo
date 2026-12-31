"""
重新创建 ocean_do 表并导入缓存数据（方案 A）
=========================================================================
背景：Supabase 项目因磁盘超限被暂停，恢复后 ocean_do 表丢失。
策略：从本地缓存 _sampled_data.csv（5.4 万行）重新建表 + 导入。
  - 完整 schema 与 OceanDO 模型一致
  - 缺失字段（day/time_minute/qc_flag/data_source_id）填默认值
  - 使用 PostgreSQL COPY FROM STDIN（单次连接流式灌入，最快最稳）
  - 带重试：连接被拒时等待 5 秒重试，最多 20 次
  - 数据导入后再建索引（更快）
  - VACUUM 回收空间
=========================================================================
"""
from __future__ import annotations

import io
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

BASE = Path(__file__).resolve().parent.parent
env = (BASE / ".env").read_text(encoding="utf-8")
url = [l.split("=", 1)[1].strip() for l in env.splitlines() if l.startswith("DATABASE_URL")][0]

CACHE = BASE / "models" / "_sampled_data.csv"

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS ocean_do (
    id            BIGSERIAL PRIMARY KEY,
    longitude     DOUBLE PRECISION,
    latitude      DOUBLE PRECISION,
    depth         DOUBLE PRECISION,
    year          INTEGER,
    month         INTEGER,
    day           INTEGER,
    time_minute   DOUBLE PRECISION,
    qc_flag       INTEGER,
    data_source_id INTEGER,
    do_value      DOUBLE PRECISION
)
"""

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_ocean_do_location ON ocean_do (longitude, latitude, depth)",
    "CREATE INDEX IF NOT EXISTS idx_ocean_do_year ON ocean_do (year)",
    "CREATE INDEX IF NOT EXISTS idx_ocean_do_do_value ON ocean_do (do_value)",
]

MAX_RETRIES = 20
RETRY_WAIT = 5  # 秒


def connect_with_retry(engine):
    """带重试的连接：pooler 冷启动期会间歇性拒绝连接。"""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            conn = engine.connect()
            return conn
        except Exception as ex:
            msg = str(ex)[:80]
            print(f"    连接失败(第{attempt}次): {msg}，{RETRY_WAIT}s 后重试...")
            time.sleep(RETRY_WAIT)
    raise RuntimeError(f"连续 {MAX_RETRIES} 次连接失败，放弃")


def main():
    print(f"读取缓存: {CACHE.name}")
    df = pd.read_csv(CACHE)
    print(f"缓存行数: {len(df):,}")

    # 准备数据，补默认字段
    df = df.copy()
    df["day"] = 1
    df["time_minute"] = 0.0
    df["qc_flag"] = 0
    df["data_source_id"] = 1
    cols = ["longitude", "latitude", "depth", "year", "month",
            "day", "time_minute", "qc_flag", "data_source_id", "do_value"]
    df = df[cols]

    engine = create_engine(url, isolation_level="AUTOCOMMIT")

    # ---- 1. 确保表存在 ----
    print("\n[1/5] 检查表是否存在...")
    conn = connect_with_retry(engine)
    r = conn.execute(text("SELECT EXISTS (SELECT FROM pg_tables WHERE tablename='ocean_do')"))
    exists = r.fetchone()[0]
    if not exists:
        print("    表不存在，创建中...")
        conn.execute(text(CREATE_TABLE_SQL))
        start_row = 0
    else:
        r = conn.execute(text("SELECT count(*) FROM ocean_do"))
        start_row = r.fetchone()[0]
        print(f"    表已存在，已有 {start_row:,} 行")
    conn.close()

    # ---- 2. 用 COPY 导入（跳过已导入的行）----
    if start_row >= len(df):
        print(f"[2/5] 已有 {start_row:,} 行 >= 缓存 {len(df):,} 行，跳过导入")
    else:
        remaining = df.iloc[start_row:] if start_row > 0 else df
        print(f"[2/5] COPY 导入 {len(remaining):,} 行（从第 {start_row:,} 行续传）...")
        t0 = time.time()

        # 转为 CSV 文本（COPY FROM STDIN 用）
        csv_buf = io.StringIO()
        remaining.to_csv(csv_buf, header=False, index=False)
        csv_data = csv_buf.getvalue()

        # COPY 带重试
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                conn = connect_with_retry(engine)
                # 用 psycopg3 的 copy 能力
                raw = conn.connection.dbapi_connection
                with raw.cursor().copy(
                    "COPY ocean_do (longitude, latitude, depth, year, month, "
                    "day, time_minute, qc_flag, data_source_id, do_value) "
                    "FROM STDIN WITH (FORMAT csv)"
                ) as copy:
                    copy.write(csv_data)
                conn.close()
                print(f"    COPY 完成，耗时 {time.time()-t0:.1f}s")
                break
            except Exception as ex:
                print(f"    COPY 失败(第{attempt}次): {str(ex)[:100]}，{RETRY_WAIT}s 后重试...")
                time.sleep(RETRY_WAIT)
        else:
            raise RuntimeError("COPY 连续失败，放弃")

    # ---- 3. 建索引 ----
    print("[3/5] 创建索引...")
    t0 = time.time()
    conn = connect_with_retry(engine)
    for idx in INDEXES:
        conn.execute(text(idx))
    print(f"    完成 ({time.time()-t0:.0f}s)")
    conn.close()

    # ---- 4. VACUUM ----
    print("[4/5] VACUUM ANALYZE...")
    conn = connect_with_retry(engine)
    conn.execute(text("VACUUM ANALYZE ocean_do"))
    conn.close()
    print("    完成")

    # ---- 5. 验证 ----
    print("[5/5] 验证...")
    conn = connect_with_retry(engine)
    r = conn.execute(text("SELECT count(*) FROM ocean_do"))
    print(f"    ocean_do 行数: {r.fetchone()[0]:,}")
    r = conn.execute(text("SELECT pg_size_pretty(pg_total_relation_size('ocean_do'))"))
    print(f"    ocean_do 大小: {r.fetchone()[0]}")
    r = conn.execute(text("SELECT pg_size_pretty(pg_database_size(current_database()))"))
    print(f"    数据库总大小: {r.fetchone()[0]}")
    conn.close()
    engine.dispose()

    print("\n✅ 重新建表 + 导入完成，所有 API 应已恢复正常")


if __name__ == "__main__":
    main()
