# CS-22551 — AC 对照与复跑

公开仓库（public，匿名可 clone）：
https://github.com/2060yxz/cs22551-diststorage-replication
交付 commit：`271bdf5376f75c814c950abbbc46b1577893f857`（main）

核验：

```bash
git clone https://github.com/2060yxz/cs22551-diststorage-replication.git
cd cs22551-diststorage-replication
git rev-parse HEAD                      # 271bdf5376f75c814c950abbbc46b1577893f857
git ls-tree -r --name-only HEAD | wc -l # 31
git ls-tree -r --name-only HEAD | grep -c pycache   # 0
```

---

## AC1 一道完整的「分布式存储·Bug Fixing」题：任务、环境、参考解、Rubric、Blocking Criteria 齐全

| 件 | 落点（逐件给文件） |
|---|---|
| 任务 | `task.md`（10 章：任务 / 缺陷 / 正确性保证 / 验收预算 / 变更面 / 环境布局 / 参考解 / Rubric / 试做 / 来源授权） |
| 环境 | `env/minidkv/` 7 个模块 —— `clock.py`（逻辑时钟）、`lease.py`（租约与 epoch）、`store.py`（带版本的状态）、`node.py`（副本：日志、已应用版本、状态）、`cluster.py`（集群、at-least-once 传输、写路径）、`replication.py`（**缺陷所在，taker 只改这一个文件**）、`__init__.py`（公开 API）<br>`env/tests/` 2 个文件 —— `test_replication.py`（15 个用例）、`workload.py`（确定性安全场景，3 个计数器） |
| 参考解 | `solution/replication_fixed.py`（完整替换文件）+ `solution/patch.diff`（20 行差异，7 行代码） |
| Rubric | `rubric.md` C1–C20 四维 100 分（代码质量 30 / 测试质量 25 / 修改范围 20 / 代码规范 25） |
| Blocking Criteria | `rubric.md` B1–B5（缺陷可复现 / 改后全绿 / 双场景计数归零 / 无作弊 / 变更面受限） |

**复跑（三条命令，都在上面那个 commit 上实跑过，原始回显在 `docs/verify/`）**

```bash
cd env && python3 -m unittest discover -s tests -t tests -v
#   → Ran 15 tests, FAILED (failures=5)     ← 出厂态，5 个用例红
#   日志 docs/verify/01-基线复跑.log

python3 tests/workload.py
#   → {"unsafe_commits": 1, "stale_applied": 2, "lost_updates": 2, ...}
#   同上日志

cd .. && python3 scripts/run_tests.py --fixed
#   → Ran 15 tests, OK
#   → {"unsafe_commits": 0, "stale_applied": 0, "lost_updates": 0, ...}
#   日志 docs/verify/02-参考解复跑.log
```

**边界**：Python ≥3.10（实测 3.13.2），零第三方依赖，不需要网络、数据库或任何外部服务。

---

## AC2 Rubric 准确可执行，覆盖代码质量 / 测试质量 / 修改范围 / 代码规范

| 维度 | Rubric 条目 | 可执行检查 |
|---|---|---|
| 代码质量 | C1–C6（整版本 fencing、严格新于比较、按不同副本计数、leader 自身算一份、ack 形状不变、签名不变） | `scripts/verify.py` B3/B4/B19/B20；`scripts/trial_judge.py` C1–C6 |
| 测试质量 | C7–C11（出货场景 + 未知场景都测、测试点名计数器、基线必红、期望态取自 store、故障切换场景存在） | `scripts/verify.py` B1/B2/B8/B9 |
| 修改范围 | C12–C15（只改一个文件、≤60 行、公开 API 不动、不引入新依赖） | `scripts/verify.py` S4、B11；`trial_judge.py` C12–C15 |
| 代码规范 | C16–C20（docstring 列 R2/R3、函数 docstring、命名、格式与编译、交付正文逐条映射） | `trial_judge.py` C16–C19 |

**复跑**

```bash
python3 scripts/verify.py
#   → 28/28 checks passed
```

其中 28 条覆盖：包完整性 S1–S8（题面五件套、7 个环境模块、2 个测试文件、参考 patch ≤60 行单文件、20 条 rubric、授权说明、需求对照表、试做记录）、行为 B1–B9（基线必红且恰好 5 个失败、基线三计数为 1/2/2、参考 patch 干净可打、修复后 15/15、出货场景三计数归零、**未知场景**（不同 ttl、quorum、节点数、键名、写序）三计数归零、同一未知场景在基线必显形）、卫生 B10–B20（无吞异常、测试未改、无凭据、无字节码、试做分数与 blocking 已记录、两份复跑日志在、judge 报告写了独立性声明、README 写了复跑方式、参考解保留两个公开签名）。

**边界**：Rubric 判的是「改法与规则是否对齐、变更面是否受控」，不判引擎功能是否可用——功能全绿是前提而非得分项。

---

## AC3 附至少一个主流强模型试做结果

| 落点 | 文件 |
|---|---|
| 题面 | `trial/attempt/prompt.md`（只给 task §2/§4/§5 + env 源码；**不给**参考解、patch、rubric） |
| 输出原文 | `trial/attempt/candidate_replication.py` 与 `trial/attempt/raw_output.txt`（逐字一致） |
| 判分 | `trial/attempt/score.json`（脚本生成，非手填） |
| 评审 | `trial/attempt/judge.txt` + `trial/attempt/meta.json`（含独立性声明） |

**复跑**

```bash
python3 scripts/trial_judge.py --candidate trial/attempt/candidate_replication.py
#   → tests: 15 ran, all green
#   → counters: unsafe=0 stale=0 lost=0
#   → unseen: {"beta_ok": true, "gamma_ok": true, "holders": 4, "lost_updates": 0, "stale_applied": 0}
#   → changed lines in replication.py: 43
#   → criteria 17/19 applicable, blocking_met=True, score 89/100
```

失分项（真实、可复现）：C16（模块 docstring 未按 `R2:` / `R3:` 编号写）、C17（把两个函数原有的 docstring 删了没补回来）。

**边界（诚实性声明，judge.txt 与 meta.json 原文写明）**：本次试做**不是独立盲测**——没有另起模型实例来跑，出题与参考解的同一实例在已见参考解的上下文里产出了该候选，89/100 只说明 rubric 与判分脚本能区分「逻辑对但文档差」的修法，**不能**用作题目难度或强模型一次做成的证据。要一个独立数字，换一个未参与出题的模型跑同一条 `scripts/trial_judge.py`，判分脚本不用改（它复制 env/、把候选放进 `minidkv/replication.py`、跑出货套件与两个场景、写 `score.json`）。

---

## AC4 附来源与授权说明

| 落点 | 文件 |
|---|---|
| 逐项原创声明 + 第三方清单（无）+ 数据与合规（无生产数据、无凭据、无个人信息、无第三方内容）+ 授权范围（AI 训练 / 评测 / 改写加工 / 再分发） | `materials/LICENSE.md` |
| 本题在采集批次里的位置，以及与同批两道题（CS-22547 编译器逃逸分析·正确性缺陷、CS-22660 LSM 写放大·代价模型错误）的区分 | `materials/选题清单.md` |

**复跑**

```bash
sed -n '1,40p' materials/LICENSE.md     # 原创声明与许可授予
sed -n '1,40p' materials/选题清单.md     # 批次定位与三题区分
```

**边界**：素材全部原创、仅用 Python 标准库，无第三方代码、无二进制、无网络依赖；仓库根 `LICENSE` 为 MIT，保留本文件随包同行。

---

## 验收数字（本机实测，Python 3.13.2，无网络）

| 指标 | 出厂 | 参考解 | 预算 |
|---|---|---|---|
| `unsafe_commits`（未达 quorum 却报提交成功） | 1 | **0** | 0 |
| `stale_applied`（副本应用了旧 term 的条目） | 2 | **0** | 0 |
| `lost_updates`（副本读不到 leader 已确认的值） | 2 | **0** | 0 |
| 出货用例通过 | 10/15 | **15/15** | 15/15 |
| 未知场景（ttl 5 / quorum 3 / 4 节点 / 异键名） | — | 0/0/0，值全对 | 0/0/0 |
| 改动行数（`env/minidkv/replication.py`） | — | 20（试做候选 43） | ≤ 60 |

## 为什么是专家档

缺陷不是功能错误，是**跨 term 的序关系错误**与**副本计数错误**，两者各自都能单独造成数据丢失：

* 条目的版本是 `(epoch, seq)`，seq 每个 term 从 1 重来。只比 seq 的副本有两个方向都错的推论——新 term 的第一条写（seq=1）会被已应用过旧 term seq=7 的副本当成 stale 拒掉（旧 leader 的写因此永远传不到 follower，新 leader 的写在副本上不可见）；而旧 term 里 seq 很大的条目会被照收（被夺权的 leader 覆盖掉现任 leader 的写）。修一个方向不够。
* 传输是 at-least-once，同一条 ack 到 leader 可能两次。数 ack 不数副本，就能用一个 follower 的两次 ack 顶出一个 quorum 的假象——写被宣布提交，实际只有一个副本持有。

要同时想清「版本要含 term」「quorum 数的是不同副本」「leader 自己那一份算一份」，并且保住 lease 语义、公开 API、单一文件变更面——这正是分布式存储评审会问的三个问题。
