from __future__ import annotations

import asyncio
import json
import subprocess
import tarfile
from pathlib import Path

import edge_tts

VOICE = "zh-CN-YunyangNeural"
RATE = "-2%"

SEGMENTS = [
    {
        "id": "s01",
        "title": "封面开场",
        "text": "各位评委老师好！我们是中国人民公安大学格物智创队。今天展示第十一届华为ICT大赛中国创新赛赛题一的作品：BidAudit AI，基于华为云的招投标与合同双引擎智能审查平台。",
        "subtitle": "中国人民公安大学·格物智创队：BidAudit AI —— 基于华为云的招投标与合同双引擎智能审查平台。",
    },
    {
        "id": "s02",
        "title": "痛点与价值",
        "text": "政企招投标与商业合同动辄上百页。工期、质保和保证金分散在多个章节，人工跨页核对耗时两到三小时，一旦漏看前后矛盾或保证金超过项目估算价百分之二法定上限，就会直接废标。而把整篇标书直接交给通用大模型，又极易出现算术幻觉和长文本漏检。",
        "subtitle": "百页标书人工核对耗时易废标；通用大模型直出则存在严重算术幻觉与长文本漏检。",
    },
    {
        "id": "s03",
        "title": "双引擎解耦架构",
        "text": "为此我们不做聊天框套壳，而是设计防幻觉双引擎解耦架构：先按目录层级切分为章节树，再把精确算术核算与跨章规则比对剥离出大模型，交由 Python Decimal 确定性引擎兜底，让大模型专注审查隐晦霸王条款。",
        "subtitle": "防幻觉双引擎解耦：章节树分片 + Decimal 确定性算术/红线兜底 + 大模型并发语义抽取。",
    },
    {
        "id": "s04",
        "title": "华为云全栈落地",
        "text": "系统深度融合华为云全栈能力：研发阶段以华为云码道 CodeArts 代码智能体驱动模块构建与单测回归；生产环境已在华为云西南贵阳一全栈公网部署，打通弹性云服务器、RDS PostgreSQL 十六、DCS Redis 六点零，以及华为云大模型服务平台的盘古二点一 Pro 与 DeepSeek 四点一双旗舰模型。",
        "subtitle": "华为云西南-贵阳一公网全栈部署（1.95.39.145）：ECS + RDS PG16 + DCS Redis + 盘古 2.1 Pro / DeepSeek 4.1。",
    },
    {
        "id": "s05",
        "title": "云端实机一：13项风险全检",
        "text": "现在进入华为云公网生产版实机演示。顶部状态栏可以看到西南贵阳一、RDS、Redis 与盘古二点一 Pro 全部在线。载入智慧园区算力中心复合缺陷标书，双引擎共检出十三项高危风险，包括三项算术异常、六项跨章与红线违规、以及四条大模型抽取的隐蔽霸王条款，并在左侧原件自动标红定位。",
        "subtitle": "华为云生产版实机（1.95.39.145）：四件套全绿，检出 13 项高危风险（算术3/红线6/盘古语义4），原文标红定位。",
    },
    {
        "id": "s06",
        "title": "云端实机二：Decimal财务对账",
        "text": "来看下方内置的 Python Decimal 财务精准对账账本。核心万兆交换机四台乘五万元应为二十万元，表内错填二十二万，两万元差额被精准锁定；同时一举捕获分项累加差额三万元，以及人民币大写壹佰贰拾万与小写壹佰贰拾五万元不一致的废标隐患。",
        "subtitle": "Decimal 财务对账账本：精准锁定 4×5万≠22万、累加偏差 3 万及大写 120 万≠小写 125 万。",
    },
    {
        "id": "s07",
        "title": "云端实机三：红线与盘古语义",
        "text": "再看跨章一致性与语义引擎：依据招投标法实施条例第二十六条，系统按估算价百分之二上限并以最高限价近似核验，自动抓出保证金超标、工期与质保前后冲突、以及分期付款合计仅百分之九十五等六项违规；华为盘古二点一 Pro 则精准揪出四条主观验收与背景知识产权霸王条款，二次命中 Redis 缓存仅需一点七毫秒。",
        "subtitle": "按估算价 2%（限价近似）检出保证金超标等 6 项违规；盘古 2.1 Pro 揪出 4 条霸王条款，DCS 缓存命中 1.70ms。",
    },
    {
        "id": "s08",
        "title": "云端实机四：一键Word交付",
        "text": "审查完成后点击导出按钮，系统自动生成交付级 Word 合规审查报告，按高危标红分级成表，附带章节定位、差额验算与法规整改建议，法务和投标经理可直接下载发函。",
        "subtitle": "一键导出交付级 Word 审查报告（.docx）：高危标红分级成表，附法规依据与整改建议。",
    },
    {
        "id": "s09",
        "title": "120份多行业受控消融",
        "text": "在定量评测方面，我们构建了覆盖六大行业差异化采购清单的一百二十份章节级精简受控测试集。四组消融显示，纯字面关键词基线 F1 仅百分之七点零四，单引擎语义基线为百分之二十三点一二，加入算术核验后升至百分之七十四点六七，全双引擎协同在该受控集上实现精确率与召回率均达百分百、洁净对照零误报。同时我们客观说明，真实公开政采非结构化长标书的泛化能力仍待后续公开数据进一步验证。",
        "subtitle": "120 份 6 行业受控消融：F1 从 7.04% / 23.12% 跃升至 100.0%（精确率与召回率均 100%，注明受控集边界）。",
    },
    {
        "id": "s10",
        "title": "单卡GPU真实盲测",
        "text": "为验证未见语义条款的泛化能力，我们在单卡 T4 GPU 上加载真实开源大模型 Qwen2.5-3B 开展二十四份盲测。纯大模型单次直出在算术与跨章冲突上召回均为零，综合 F1 仅百分之三十七点二一；经双引擎解耦后，未见语义召回率从百分之六十一点五四跃升至百分百，单篇推理耗时从一点九七秒降至零点二七秒，提速七点三倍。",
        "subtitle": "单卡 GPU (T4) · Qwen2.5-3B 24 份盲测：纯 LLM F1 仅 37.21%；双引擎解耦后 F1 100% 且提速 7.3×。",
    },
    {
        "id": "s11",
        "title": "200页压测与复现",
        "text": "在十到二百页的长文档压测中，近十万字标书的确定性扫描仅需四点九毫秒，耗时随篇幅呈近线性增长，大文档有效摊薄固定初始化开销。全部五组单元测试、一百二十份受控消融与单卡 GPU 盲测均可通过命令行一键复现。",
        "subtitle": "200 页长标书确定性扫描仅 4.90 ms（近线性扩展）；全套单测、消融与 GPU 盲测支持一键复现。",
    },
    {
        "id": "s12",
        "title": "演进路线与致谢",
        "text": "初赛阶段我们已完成双引擎核心与华为云西南贵阳一公网全栈上线；后续将接入文字识别支持扫描件标书，并拓展真实政采公开数据集盲测。用确定性守护每一分报价，用华为云 AI 重塑招投标合规风控。中国人民公安大学格物智创队，感谢各位评委审阅！",
        "subtitle": "已完成华为云全栈公网部署；后续拓展扫描件 OCR 与公开政采盲测。中国人民公安大学·格物智创队致谢！",
    },
]


async def _synth_one(seg: dict, out_dir: Path) -> dict:
    mp3_path = out_dir / f"{seg['id']}.mp3"
    comm = edge_tts.Communicate(seg["text"], voice=VOICE, rate=RATE)
    await comm.save(str(mp3_path))
    dur_str = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3_path)],
        text=True,
    ).strip()
    dur = round(float(dur_str), 3)
    print(f"{seg['id']} ({seg['title']}): {dur:.2f}s")
    return {**seg, "file": mp3_path.name, "duration": dur}


async def main() -> None:
    out_dir = Path("/content/vo_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = await asyncio.gather(*(_synth_one(seg, out_dir) for seg in SEGMENTS))
    meta = list(meta)

    (out_dir / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    with tarfile.open("/content/vo_bundle.tar.gz", "w:gz") as tf:
        tf.add(out_dir, arcname="audio")
    total_dur = sum(x["duration"] for x in meta)
    print(f"TTS bundle ready! Total speech duration: {total_dur:.2f}s ({total_dur/60:.2f} min)")


if __name__ == "__main__":
    import threading
    err = []
    def _runner():
        try:
            asyncio.run(main())
        except Exception as e:
            err.append(e)
    t = threading.Thread(target=_runner)
    t.start()
    t.join()
    if err:
        raise err[0]
