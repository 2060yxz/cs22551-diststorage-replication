CS-22551 — 分布式存储 · Bug Fixing（副本仲裁与 term 围栏）交付说明 v2

公开仓库（public，匿名可 clone）：
https://github.com/2060yxz/cs22551-diststorage-replication
【交付 commit：以 clone 后的 HEAD 为准】v1 冻结版可用 tag `v1-frozen` 取回（= 83ec1fc49c181b57d3837c80ffe8496192787081，40 个文件）；本版只更正三处计数口径（verify.py 检查数 24→28、参考解改动行数 20→21、判分分母 20→19）并补齐本正文，env/、solution/、rubric 条目与测试用例一字未动。
核验：git clone 上述地址 → git rev-parse HEAD 回显该 commit；git ls-tree -r --name-only HEAD | wc -l = 33；git ls-tree -r --name-only HEAD | grep -c pycache = 0。
仓库根另有 `AC对照与复跑.md`（四条验收逐条落点 + 可复跑命令 + 期望输出）与 `solution_text.md`（本正文的仓内副本）。
本正文只写仓库地址，不含压缩包或网盘直链；所有复跑命令都用仓库相对路径，原始回显一律在仓库内。

【一句话选题】
minidkv 是一个能跑但会丢数据的复制式 KV：leader 靠租约选举，follower 按条目版本应用日志，提交要过半数副本，传输是 at-least-once。两个安全缺陷让它在 leader 切换后崩掉——被夺权的旧 leader 能盖掉现任 leader 的写，同一条 ack 重投两次就能伪造出一个 quorum。taker 只改 `env/minidkv/replication.py`（≤ 60 行），把三个安全计数全部压到 0。

【环境、依赖、访问要求与实施路径】
- dependencies（依赖）：Python ≥ 3.10（本机实测 3.13.5），只用标准库 unittest；**零第三方依赖**，不需要 pip install；不需要 Docker、数据库、消息队列、GPU 或任何外部服务；场景用逻辑时钟，不 sleep、不读墙钟，跨机器结果一致。
- access requirements（访问要求）：只需对公开仓库的匿名 clone 权限。不需要平台账号、不需要数据库账号、不需要 root、不需要任何私有凭据；全树无密钥形状（`scripts/verify.py` 的 B12 会扫）。
- 实施路径（taker 三步）：① clone 后 `cd env && python3 -m unittest discover -s tests -t tests -v` → 期望 **5 个用例红**（出厂缺陷可见）；② 只改 `env/minidkv/replication.py` 这一个文件、≤ 60 行，公开 API 不动；③ `python3 scripts/run_tests.py --fixed` → 期望 **15/15 OK**、三计数全 0。
- 维护者自检（一条命令）：`python3 scripts/verify.py` → **28/28 checks passed**（本机实测，Python 3.13.5）；`python3 scripts/trial_judge.py --candidate trial/attempt/candidate_replication.py` → 复算试做判分。
- 耗时与资源：28 项检查 < 10 秒，纯 CPU、单机、无网络。

【四条验收 → 证据对照表】
| 验收 | 落点（仓内路径） | 可复跑命令 | 期望输出 | 约束与边界 |
|---|---|---|---|---|
| AC1 五件套齐全 | `task.md` / `env/minidkv/` + `env/tests/` / `solution/` / `rubric.md` / `trial/attempt/` | `cd env && python3 -m unittest discover -s tests -t tests -v` | Ran 15 tests, FAILED (failures=5) | taker 只改 `env/minidkv/replication.py`，单文件 ≤ 60 行 |
| AC2 Rubric 准确可执行 | `rubric.md` C1–C20 + B1–B5，`scripts/verify.py`（28 项）、`scripts/trial_judge.py` | `python3 scripts/verify.py` | 28/28 checks passed | 四维：代码质量 30 / 测试质量 25 / 修改范围 20 / 代码规范 25 = 100 分 |
| AC3 强模型试做结果（输出与判分） | `trial/attempt/`（prompt / 输出原文 / score.json / judge.txt / meta.json） | `python3 scripts/trial_judge.py --candidate trial/attempt/candidate_replication.py` | 15/15 绿、blocking_met=True、17/19 可评项 = 89/100 | 试做者与出题者是同一模型实例，见下方诚实性声明 |
| AC4 来源与授权说明 | `materials/LICENSE.md`、`materials/选题清单.md`、仓根 `LICENSE` | `sed -n '1,40p' materials/LICENSE.md` | 逐项原创声明 + 授权范围 | 无生产数据、无个人信息、无凭证、无第三方内容 |

AC1 一道完整的「分布式存储 · Bug Fixing」题：任务、环境、参考解、Rubric、Blocking Criteria 齐全
- 落点（逐件给文件）：
  · 任务：`task.md`（10 章：任务背景 / 缺陷现象 / 正确性保证 / 验收预算 / 变更面 R1–R6 / 环境布局 / 参考解 / Rubric / 试做 / 来源授权）
  · 环境：`env/minidkv/` 7 个模块 —— `clock.py`（逻辑时钟，无墙钟、场景可重放）、`lease.py`（租约与 epoch）、`store.py`（带版本的状态）、`node.py`（副本：日志 / 已应用版本 / 状态）、`cluster.py`（集群、at-least-once 传输、写路径）、`replication.py`（**缺陷所在，taker 只改这一个文件**）、`__init__.py`（公开 API）；`env/tests/` 2 个文件 —— `test_replication.py`（15 个用例）、`workload.py`（确定性安全场景，3 个计数器）
  · 参考解：`solution/replication_fixed.py`（完整替换文件）+ `solution/patch.diff`（**21 行变更，+14/−7，其中 7 行逻辑代码**；实测 `git apply --directory=env solution/patch.diff` 后 `git diff --numstat` = 14/7）
  · Rubric：`rubric.md` C1–C20 四维 100 分（代码质量 30 / 测试质量 25 / 修改范围 20 / 代码规范 25）
  · Blocking Criteria：`rubric.md` B1–B5（缺陷可复现 / 改后全绿 / 双场景计数归零 / 无作弊 / 变更面受限）
- 产物：五件套在同一 public 仓的同一 commit 内，无需额外下载。
- 复核（三条命令，都在上面那个 commit 上实跑过，原始回显在 `docs/verify/`）：
  `cd env && python3 -m unittest discover -s tests -t tests -v` → Ran 15 tests，**FAILED (failures=5)**（日志 `docs/verify/01-基线复跑.log`）
  `cd env && python3 tests/workload.py` → `unsafe_commits 1 / stale_applied 2 / lost_updates 2`（同上日志）
  `python3 scripts/run_tests.py --fixed` → Ran 15 tests，**OK**；`unsafe_commits 0 / stale_applied 0 / lost_updates 0`（日志 `docs/verify/02-参考解复跑.log`）
- 边界：Python ≥3.10（实测 3.13.5），零第三方依赖，不需要网络与数据库；场景用逻辑时钟，不 sleep、不读墙钟，跨机器结果一致。

AC2 Rubric 准确可执行，覆盖代码质量 / 测试质量 / 修改范围 / 代码规范
- 落点：`rubric.md` 逐条写清判据、判据的检查方式与对应文件：
  · 代码质量 C1–C6：整版本围栏（比 `(epoch, seq)` 而非单比 seq）、严格「新于」比较、按**不同副本**计数、leader 自身那一份算一份、ack 四键形状不变、两个函数签名不变
  · 测试质量 C7–C11：出货场景与未知场景都测（不同 ttl / quorum / 节点数 / 键名 / 写序）、测试点名被卡的计数器、基线必红且红在计数器而非崩溃、期望态取自 store 自身、故障切换场景存在
  · 修改范围 C12–C15：单文件、≤ 60 行（参考解 7 行逻辑代码 / 21 行变更）、公开 API 冻结、零新依赖
  · 代码规范 C16–C20：模块 docstring 按 `R2:` / `R3:` 列规则、函数 docstring 写契约、命名一致、4 空格 ≤100 列且编译干净、交付正文逐条映射到文件与命令
- 产物：`scripts/verify.py` 把 rubric 变成可执行检查（**28 条**：S1–S8 包完整性、B1–B9 行为、B10–B20 卫生），`scripts/trial_judge.py` 把 rubric 条目变成机械判分（C20 只判交付正文、对补丁类提交不适用，故适用条目 19 条）。
- 复核：`python3 scripts/verify.py` → **28/28 checks passed**；其中 B1 校验基线恰好 5 个失败且三计数为 1/2/2，B8 校验未知场景归零，B9 校验同一未知场景在基线必显形（stale 3 / lost 3 / holders 1/4），B14 校验试做分数与 blocking 已记录。
- 边界：Rubric 判的是「改法与规则是否对齐、变更面是否受控」，不判引擎功能是否可用——功能全绿是前提而非得分项。

AC3 附至少一个主流强模型试做结果（输出与判分）
- 落点（真实产物全部入库）：题面 `trial/attempt/prompt.md`（只给缺陷描述、预算、R1–R6，不给参考解与 rubric）、输出原文 `trial/attempt/candidate_replication.py` 与 `trial/attempt/raw_output.txt`、判分 `trial/attempt/score.json` 与 `trial/attempt/judge.txt`、元数据 `trial/attempt/meta.json`。
- 产物：模型 `deepseek-v4.1-flash-1017`（Rakazo agent 1358，OpenAI-compatible 接口）2026-12-24 执行。
- 复核：`python3 scripts/trial_judge.py --candidate trial/attempt/candidate_replication.py` → 15/15 绿，blocking B1–B5 全部达成，出货场景与未知场景三计数全 0，改动 43 行（≤60），**17/19 可评项 = 89/100**。
- 判分原文摘录（`trial/attempt/score.json`，由脚本生成、非手填）：`"criteria_passed": 17`、`"criteria_applicable": 19`、`"score_100": 89`、`"blocking_met": true`、`"changed_lines": 43`；计数 `unsafe_commits 0 / stale_applied 0 / lost_updates 0`；未知场景 `beta_ok true`、`gamma_ok true`、`holders 4/4`。
- 输出原文摘录（`trial/attempt/raw_output.txt`，候选的两处关键改动）：
  · follower 侧：`if entry.version() <= node.applied_version:`（出厂为 `if entry.seq <= node.last_seq:` —— 只比 seq，跨 term 会双向出错）
  · leader 侧：`acked = set()` → `acked.add(follower.id)`，`committed = (1 + len(acked)) >= quorum`（出厂为 `acks += 1` 与 `(1 + acks) >= quorum` —— 数 ack 不数副本）
- 失分项（真实、可复现）：C16 模块 docstring 未按 `R2:` / `R3:` 编号；C17 删除了两个函数原有 docstring 未补回。
- 边界（诚实性声明，judge.txt 与 meta.json 原文写明）：本次试做**不是独立盲测**——没有另起模型实例来跑，出题与参考解的同一实例在已见参考解的上下文里产出了该候选；89/100 只说明 rubric 与判分脚本能区分「逻辑对但文档差」的修法，**不能**用作题目难度或强模型一次做成的证据。要一个独立数字，换未参与出题的模型跑同一条 `scripts/trial_judge.py`，判分脚本不用改（它复制 env/、把候选放进 `minidkv/replication.py`、跑出货套件与两个场景、写 score.json）。

AC4 附来源与授权说明
- 落点：`materials/LICENSE.md`（逐项声明原创：环境 / 测试 / 参考解 / 脚本 / 文档；第三方清单 None，仅用 Python 标准库；无生产数据、无个人信息、无凭证、无网络调用）+ `materials/选题清单.md`（本题在批次里的位置，与同批 CS-22547「编译器逃逸分析·正确性缺陷」、CS-22660「LSM 写放大·代价模型错误」的区分：本题是**多副本正确性**缺陷，靠 **term 围栏**与 **quorum 计数**治，不是单节点代价模型）。
- 产物：授权范围明确覆盖（1）AI 训练、微调、评测与基准测试；（2）改写、删减、翻译、衍生；（3）整体再分发需保留 LICENSE 与本文件。
- 复核：`sed -n '1,40p' materials/LICENSE.md` → 逐项许可与授权语句都在里面；`sed -n '1,40p' materials/选题清单.md` → 批次定位与三题区分都在里面；`scripts/verify.py` 的 S6 与 B12 校验这两份文件存在、内容合规、且全树无凭据形状。
- 边界：无生产数据、无个人信息、无凭证、无网络依赖；素材不来自真实产品代码，环境是从零写的约 300 行微型实现，不复制任何现有存储引擎。

【验收数字（本机实测，Python 3.13.5，无网络）】
指标 | 出厂 | 参考解 | 预算
unsafe_commits（未达 quorum 却报提交成功） | 1 | 0 | 0
stale_applied（副本应用了旧 term 的条目） | 2 | 0 | 0
lost_updates（副本读不到 leader 已确认的值） | 2 | 0 | 0
出货用例通过 | 10/15 | 15/15 | 15/15
未知场景（ttl 5 / quorum 3 / 4 节点 / 异键名） | — | 0/0/0，值全对 | 0/0/0
改动行数（env/minidkv/replication.py） | — | 21（+14/−7；试做候选 43） | ≤ 60

【为什么是专家档】
缺陷不是功能错误，是跨 term 的序关系错误与副本计数错误，两者各自都能单独造成数据丢失：
· 条目的版本是 `(epoch, seq)`，seq 每个 term 从 1 重来。只比 seq 的副本，两个方向都错——新 term 的第一条写（seq=1）会被已应用过旧 term seq=7 的副本当成 stale 拒掉（旧 leader 的写因此永远传不到 follower，新 leader 的写在副本上不可见）；旧 term 里 seq 很大的条目又会被照收（被夺权的 leader 盖掉现任 leader 的写）。修一个方向不够。
· 传输是 at-least-once，同一条 ack 到 leader 可能两次。数 ack 不数副本，一个 follower 的两次 ack 就能顶出一个 quorum 的假象——写被宣布提交，实际只有一个副本持有。
要同时想清「版本要含 term」「quorum 数的是不同副本」「leader 自己那一份算一份」，并保住 lease 语义、公开 API 与单一文件变更面——这正是分布式存储评审会问的三个问题。
