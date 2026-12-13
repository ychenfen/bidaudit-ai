# BidAudit AI — 招投标与合同“语义+规则算术”双引擎智能审查平台

第十一届华为ICT大赛（创新赛·赛题1：基于华为云产品打造AI创新应用）参赛项目。

## 一、核心架构与华为云技术栈

- **开发提效（CodeArts 代码智能体）**：辅助完成需求拆解、FastAPI 后端引擎、SQLAlchemy 数据模型、单元测试与 Dockerfile/Compose 部署配置生成。
- **大模型服务（华为云 MaaS / ModelArts Studio）**：通过标准 OpenAI 兼容协议并发接入华为盘古 `openpangu-2.1-pro` 与 `deepseek-v4.1-flash-1017` 双旗舰模型进行分片语义条款抽取；支持在无云端凭证时自动回退到本地确定性抽取器。
- **关系型数据库（华为云 RDS PostgreSQL 16）**：持久化审查任务（`audit_tasks`）与风险证据（`audit_findings`），本地开发默认回退 SQLite。
- **缓存与进度总线（华为云 DCS Redis 6.0）**：存储长文档分片审查实时进度（SSE 推送）与语义指纹秒级缓存，本地开发默认回退进程内 TTL 缓存。
- **开源仓库**：https://github.com/ychenfen/bidaudit-ai
- **线上体验地址（华为云西南-贵阳一）**：`http://1.95.39.145`（ECS + RDS PG16 + DCS Redis + MaaS 全栈实机运行）。

## 二、快速启动与本地复现

```bash
# 1. 创建并激活虚拟环境
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

# 2. 运行单元测试
pytest backend/tests/test_engines.py -v

# 3. 复现 120 份 6 大行业受控基准集（单份约550字）4 组消融评测与 10~200 页近线性压测
LLM_MODE=offline python eval/run_benchmark.py

# 4. 复现 60 份独立难度测试集（3 种版式 + 硬负例 + 换说法语义陷阱，离线模式）
LLM_MODE=offline python eval/run_hardset.py
#    如需把华为云线上版（MaaS 实调）结果一起打分：
#    LLM_MODE=offline python eval/run_hardset.py --live-results eval/results/hardset_live_maas.json

# 5. 复现单卡 GPU (T4) 真实 Qwen2.5-3B-Instruct 24 份盲测对照实验
colab run --gpu T4 eval/colab_qwen_eval.py

# 6. 启动 Web 服务（访问 http://127.0.0.1:8000）
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

## 三、评测说明与已知边界

- **120 份受控基准集**（`eval/generate_dataset.py`）：单模板章节级样本（约 550 字/份），用于消融验证双引擎解耦的边界，F1=100% 不代表真实标书上的泛化能力。
- **60 份独立难度测试集**（`eval/generate_hardset.py`，SEED=20261213）：与基准集、检测规则独立编写；3 种版式（招标文件式表格 / 磋商文件式条款叙述 / 合同式 ¥ 千分位表格），每份含合规写法干扰句（硬负例），12 份为纯干扰洁净对照，语义陷阱全部换说法；标签按文中真实数值计算，评测后未针对结果调整检测规则。

| 方案（独立难度测试集） | 精确率 | 召回率 | F1 | 洁净对照误报 |
| :--- | :---: | :---: | :---: | :---: |
| 纯字面关键词 / 离线单语义基线 | — | 0% | 0% | 0/12 |
| Ablation A（语义 + 算术） | 100% | 29.47% | 45.53% | 0/12 |
| BidAudit 双引擎（离线） | 100% | 62.11% | 76.62% | 0/12 |
| BidAudit 华为云线上版（盘古 2.1 Pro 实调） | 80.00% | 75.79% | 77.84% | 4/12 |

已知短板：条款叙述式报价（非表格）F1 37.84%（离线）/ 43.14%（线上）；「磋商保证金」「交付期限」等同义写法未覆盖；线上大模型会把「新产生知识产权归采购人」「参考品牌或同等档次」等合规写法误判为风险。改进后将用新种子重新生成测试集复测，避免在同一测试集上调参。

## 四、华为云生产部署

1. 复制 `.env.example` 为 `.env`，填入华为云 MaaS API Key、RDS 连接串与 DCS Redis 地址。
2. 执行 `docker compose up -d --build` 拉起完整服务栈。

## 五、许可证

本项目采用 [MIT License](./LICENSE) 开源。
