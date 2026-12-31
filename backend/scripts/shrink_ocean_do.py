"""
ocean_do 表数据精简脚本 —— 解决 Supabase 免费版磁盘超限
=========================================================================
策略：保留 id % 10 = 0 的行（约 43 万行），删除其余 90% 数据。
  - 模型训练已不受影响（本地缓存 _sampled_data.csv 仍在）
  - API 功能完全保留（stats/query/heatmap/infer 都正常）
  - 表占用从 ~700MB 降到 ~80MB，远低于 500MB 限额

执行顺序：
  1. 备份采样数据到临时表 ocean_do_sampled
  2. TRUNCATE 清空 ocean_do（同时清空索引）
  3. 把采样数据灌回 ocean_do
  4. 删除临时表
  5. VACUUM ANALYZE 回收磁盘空间

注意：此脚本必须在 Supabase 项目恢复（Active）后执行。
=========================================================================
"""
from __future__ import annotations

import time
from pathlib import Path

from sqlalchemy import create_engine, text

env = Path(".env").read_text(encoding="utf-8")
url = [l.split("=", 1)[1].strip() for l in env.splitlines() if l.startswith("DATABASE_URL")][0]
engine = create_engine(url, isolation_level="AUTOCOMMIT")


def step(label: str):
    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"{'='*60}")


def main():
    with engine.connect() as c:
        # ---- 0. 执行前检查 ----
        step("0. 执行前检查")
        r = c.execute(text("SELECT count(*) FROM ocean_do"))
        before_rows = r.fetchone()[0]
        print(f"当前行数: {before_rows:,}")

        r = c.execute(text("SELECT pg_size_pretty(pg_total_relation_size('ocean_do'))"))
        print(f"当前大小: {r.fetchone()[0]}")

        if before_rows < 500000:
            print("\n⚠️  行数已少于 50 万，无需精简，退出。")
            return

        # ---- 1. 备份采样数据 ----
        step("1. 备份 id % 10 = 0 的行到 ocean_do_sampled")
        t0 = time.time()
        c.execute(text("DROP TABLE IF EXISTS ocean_do_sampled"))
        c.execute(
            text(
                "CREATE TABLE ocean_do_sampled AS "
                "SELECT * FROM ocean_do WHERE id % 10 = 0"
            )
        )
        r = c.execute(text("SELECT count(*) FROM ocean_do_sampled"))
        sampled = r.fetchone()[0]
        print(f"备份行数: {sampled:,}  (耗时 {time.time()-t0:.1f}s)")

        # ---- 2. 清空 ocean_do ----
        step("2. TRUNCATE ocean_do（清空表 + 索引）")
        t0 = time.time()
        c.execute(text("TRUNCATE ocean_do"))
        print(f"已清空 (耗时 {time.time()-t0:.1f}s)")

        # ---- 3. 灌回采样数据 ----
        step("3. 把采样数据灌回 ocean_do")
        t0 = time.time()
        c.execute(
            text(
                "INSERT INTO ocean_do "
                "SELECT * FROM ocean_do_sampled"
            )
        )
        print(f"已灌回 (耗时 {time.time()-t0:.1f}s)")

        # ---- 4. 删除临时表 ----
        step("4. 删除临时表")
        c.execute(text("DROP TABLE ocean_do_sampled"))
        print("已删除 ocean_do_sampled")

        # ---- 5. VACUUM 回收空间 ----
        step("5. VACUUM ANALYZE（回收磁盘空间）")
        t0 = time.time()
        c.execute(text("VACUUM ANALYZE ocean_do"))
        print(f"完成 (耗时 {time.time()-t0:.1f}s)")

        # ---- 6. 执行后检查 ----
        step("6. 执行后检查")
        r = c.execute(text("SELECT count(*) FROM ocean_do"))
        after_rows = r.fetchone()[0]
        print(f"精简后行数: {after_rows:,}")

        r = c.execute(text("SELECT pg_size_pretty(pg_total_relation_size('ocean_do'))"))
        print(f"精简后大小: {r.fetchone()[0]}")

        print(f"\n✅ 精简完成：{before_rows:,} → {after_rows:,} 行")
        print(f"   磁盘占用应已大幅下降，Supabase 不会再暂停项目")


if __name__ == "__main__":
    main()
