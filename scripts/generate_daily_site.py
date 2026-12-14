from __future__ import annotations

import html
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


SECTION_TITLES = [
    "今日结论",
    "英语机构转型观察",
    "机构与课程表",
    "AI+财商+英语表达专项观察",
    "高频卖点/内容趋势",
    "新增线索",
    "对樱桃图书馆/登顶升学的启发",
    "今日可测试动作",
    "X/Twitter英文趋势观察",
    "渠道覆盖与失败说明",
]


@dataclass
class Report:
    date: str
    title: str
    summary_bullets: list[str]
    archive_headline: str
    archive_summary: str
    trend_bullets: list[str]
    detail_path: str
    sections: dict[str, str]
    source_path: str


@dataclass(frozen=True)
class MarketObservation:
    label: str
    title: str
    brief: str
    detail: str
    use_cases: list[str]
    actions: list[str]
    evidence: list[str]


def parse_report(path: Path) -> Report:
    text = path.read_text(encoding="utf-8").strip()
    lines = text.splitlines()
    title = normalize_heading(lines[0].strip())
    date_match = re.search(r"(\d{4}-\d{2}-\d{2})", title)
    if not date_match:
        raise ValueError(f"Could not find date in title: {title}")
    date = date_match.group(1)
    sections = split_sections(lines[1:])
    summary_bullets = extract_numbered_items(sections.get("今日结论", ""))
    if not summary_bullets:
        raise ValueError(f"Report has no 今日结论 bullets: {path}")
    trend_bullets = summary_bullets[:3]
    archive_headline = headline_from_bullet(summary_bullets[0])
    archive_summary = summary_bullets[1] if len(summary_bullets) > 1 else summary_bullets[0]
    return Report(
        date=date,
        title=title,
        summary_bullets=summary_bullets,
        archive_headline=archive_headline,
        archive_summary=archive_summary,
        trend_bullets=trend_bullets,
        detail_path=f"daily/{date}.html",
        sections=sections,
        source_path=str(path),
    )


def split_sections(lines: list[str]) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for raw in lines:
        line = raw.strip()
        normalized = normalize_heading(line)
        if normalized in SECTION_TITLES:
            current = normalized
            sections[current] = []
            continue
        if current is not None:
            sections[current].append(raw.rstrip())
    return {key: "\n".join(value).strip() for key, value in sections.items()}


def normalize_heading(text: str) -> str:
    return re.sub(r"^#+\s*", "", text).strip()


def extract_numbered_items(text: str) -> list[str]:
    items: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        match = re.match(r"^\d+\.\s*(.+)$", stripped)
        if match:
            items.append(match.group(1).strip())
    return items


def collect_reports(root: Path) -> list[Report]:
    paths = [
        *sorted((root / "reports").glob("shanghai-youth-ai-edu-daily-*.md")),
        *sorted(root.glob("shanghai-youth-ai-edu-daily-*.md")),
        *sorted(root.glob("shanghai-youth-ai-edu-*.md")),
    ]
    reports_by_date: dict[str, Report] = {}
    for path in paths:
        report = parse_report(path)
        reports_by_date.setdefault(report.date, report)
    return sorted(reports_by_date.values(), key=lambda report: report.date, reverse=True)


def build_site(root: Path) -> None:
    reports = collect_reports(root)
    if not reports:
        raise ValueError("No reports found in reports/")
    assets_dir = root / "assets"
    daily_dir = root / "daily"
    data_dir = root / "site-data"
    assets_dir.mkdir(parents=True, exist_ok=True)
    daily_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    write_assets(assets_dir)
    write_json_index(data_dir / "reports.json", reports)
    write_homepage(root / "index.html", reports)
    write_detail_pages(root, reports)


def write_assets(assets_dir: Path) -> None:
    css = """/* 暖灰苹果风日报站样式 */
:root {
  --bg: linear-gradient(180deg, #ebe6de 0%, #f3f0eb 38%, #e0d8ce 100%);
  --paper: rgba(255, 255, 255, 0.68);
  --paper-strong: rgba(255, 255, 255, 0.84);
  --ink: #1f1f20;
  --muted: #686259;
  --line: rgba(33, 28, 22, 0.08);
  --accent: #a95a2a;
  --link: #0a66d1;
  --shadow: 0 20px 60px rgba(76, 56, 35, 0.08);
  --radius-xl: 34px;
  --radius-lg: 26px;
  --radius-md: 18px;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "PingFang SC", "Helvetica Neue", sans-serif;
  color: var(--ink);
  background:
    radial-gradient(circle at 10% 0%, rgba(244, 209, 170, 0.42), transparent 22%),
    radial-gradient(circle at 90% 5%, rgba(255, 255, 255, 0.75), transparent 18%),
    radial-gradient(circle at 65% 100%, rgba(196, 183, 170, 0.24), transparent 28%),
    var(--bg);
}
a { color: var(--link); text-decoration: none; }
a:hover { text-decoration: underline; }
.page { width: min(1120px, calc(100vw - 32px)); margin: 0 auto; padding: 40px 0 72px; }
.hero { padding: 28px 0 24px; text-align: center; }
.eyebrow { color: var(--accent); font-size: 13px; font-weight: 700; margin-bottom: 10px; }
.hero h1 { font-size: clamp(42px, 6vw, 64px); line-height: 1.02; letter-spacing: -0.045em; margin: 0; }
.hero p { color: var(--muted); font-size: clamp(18px, 2.3vw, 22px); line-height: 1.45; max-width: 760px; margin: 18px auto 0; }
.feature, .trend-card, .summary-card, .detail-card, .archive-wrap, .toc {
  background: var(--paper);
  border: 1px solid rgba(255,255,255,0.45);
  box-shadow: var(--shadow);
  backdrop-filter: blur(14px);
}
.feature { border-radius: var(--radius-xl); padding: 28px; display: grid; grid-template-columns: 1.3fr .85fr; gap: 20px; }
.feature-copy h2 { font-size: 34px; line-height: 1.12; letter-spacing: -0.03em; margin: 8px 0 12px; }
.feature-copy p { color: var(--muted); line-height: 1.68; font-size: 17px; }
.bullet-list { margin: 20px 0 0; padding-left: 22px; line-height: 1.8; }
.summary-card { border-radius: var(--radius-lg); padding: 22px; display: flex; flex-direction: column; justify-content: space-between; }
.summary-card .date { color: var(--muted); font-size: 14px; }
.summary-card .claim { font-size: 28px; line-height: 1.18; letter-spacing: -0.03em; margin-top: 12px; }
.summary-card .cta { margin-top: 18px; color: var(--accent); font-weight: 700; }
.section { margin-top: 42px; }
.section-head { text-align: center; margin-bottom: 18px; }
.section-head h2 { font-size: 38px; line-height: 1.08; letter-spacing: -0.035em; margin: 0; }
.section-head p { color: var(--muted); font-size: 17px; margin: 8px 0 0; }
.trend-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
.trend-card { border-radius: 28px; padding: 22px; }
.trend-card .tag { color: var(--accent); font-size: 12px; font-weight: 700; margin-bottom: 10px; }
.trend-card h3 { font-size: 25px; line-height: 1.18; letter-spacing: -0.025em; margin: 0 0 10px; }
.trend-card p { color: var(--muted); font-size: 15px; line-height: 1.68; margin: 0; }
.market-section { position: relative; }
.market-board { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; align-items: start; }
.market-sticker {
  border: 1px solid rgba(139, 82, 35, 0.16);
  border-radius: 24px;
  background:
    linear-gradient(135deg, rgba(255,255,255,0.9), rgba(246, 226, 193, 0.72)),
    var(--paper);
  box-shadow: 0 14px 34px rgba(76, 56, 35, 0.08);
  overflow: hidden;
}
.market-sticker summary {
  display: grid;
  grid-template-columns: 46px 1fr;
  gap: 14px;
  padding: 18px 20px;
  cursor: pointer;
  list-style: none;
}
.market-sticker summary::-webkit-details-marker { display: none; }
.market-sticker summary::after {
  content: "展开";
  grid-column: 2;
  width: fit-content;
  margin-top: 2px;
  border-radius: 999px;
  border: 1px solid rgba(169, 90, 42, 0.18);
  color: #7a4d2f;
  background: rgba(255,255,255,0.56);
  padding: 6px 10px;
  font-size: 12px;
  font-weight: 700;
}
.market-sticker[open] summary::after { content: "收起"; }
.sticker-number {
  display: inline-grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 14px;
  background: rgba(169, 90, 42, 0.14);
  color: #7a4d2f;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}
.sticker-copy { display: grid; gap: 7px; min-width: 0; }
.sticker-category { color: var(--accent); font-size: 12px; font-weight: 800; }
.sticker-copy strong { font-size: 19px; line-height: 1.25; letter-spacing: -0.02em; overflow-wrap: anywhere; }
.sticker-copy span:last-child { color: var(--muted); font-size: 14px; line-height: 1.65; overflow-wrap: anywhere; }
.sticker-detail { padding: 0 20px 20px 80px; }
.sticker-detail p { color: var(--muted); line-height: 1.75; margin: 0 0 12px; overflow-wrap: anywhere; }
.sticker-application {
  border-left: 3px solid rgba(169, 90, 42, 0.4);
  background: rgba(255,255,255,0.44);
  border-radius: 0 16px 16px 0;
  padding: 12px 14px;
  line-height: 1.7;
  color: #4f4a43;
  overflow-wrap: anywhere;
}
.archive-wrap { border-radius: var(--radius-xl); overflow: hidden; }
.archive-item { display: grid; grid-template-columns: 120px 1fr 110px; gap: 18px; padding: 20px 24px; border-top: 1px solid var(--line); align-items: center; }
.archive-item:first-child { border-top: 0; }
.archive-item strong { font-size: 15px; }
.archive-item .headline { font-size: 18px; margin-bottom: 4px; }
.archive-item p { margin: 0; color: var(--muted); line-height: 1.6; font-size: 14px; }
.archive-item .jump { justify-self: end; color: var(--accent); font-weight: 700; }
.detail-hero { text-align: left; padding-top: 12px; }
.detail-layout { display: grid; grid-template-columns: minmax(220px, 280px) minmax(0, 1fr); gap: 24px; align-items: start; }
.toc { border-radius: 24px; padding: 18px; position: sticky; top: 18px; min-width: 0; }
.toc h3 { margin: 0 0 12px; font-size: 18px; }
.toc ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.toc a { color: var(--muted); font-size: 14px; }
.detail-card { border-radius: var(--radius-xl); padding: 28px; min-width: 0; max-width: 100%; overflow: hidden; }
.detail-card section + section { margin-top: 28px; }
.detail-card h2 { font-size: 28px; line-height: 1.15; letter-spacing: -0.025em; margin: 0 0 14px; }
.detail-card p { line-height: 1.8; margin: 10px 0; overflow-wrap: anywhere; }
.detail-card ol, .detail-card ul { padding-left: 22px; line-height: 1.8; }
.detail-card li { margin-bottom: 8px; overflow-wrap: anywhere; }
.entry-card { border: 1px solid var(--line); border-radius: 20px; padding: 16px 18px; background: var(--paper-strong); margin: 14px 0; }
.entry-card h4 { margin: 0 0 10px; font-size: 18px; }
.table-wrap { max-width: 100%; overflow-x: auto; border: 1px solid var(--line); border-radius: 20px; background: var(--paper-strong); }
table { width: 100%; border-collapse: collapse; min-width: 860px; }
th, td { text-align: left; vertical-align: top; padding: 14px 16px; border-top: 1px solid var(--line); line-height: 1.65; overflow-wrap: anywhere; }
thead th { border-top: 0; font-size: 14px; color: var(--muted); font-weight: 700; background: rgba(255,255,255,.52); }
.meta-list { display: grid; gap: 8px; margin: 0; }
.meta-row { display: grid; grid-template-columns: 140px 1fr; gap: 10px; align-items: baseline; }
.meta-row dt { color: var(--muted); font-weight: 600; }
.meta-row dd { margin: 0; }
.footer-nav { margin-top: 28px; display: flex; justify-content: space-between; gap: 12px; }
.small-note { color: var(--muted); font-size: 13px; line-height: 1.6; }
code { background: rgba(255,255,255,.7); border-radius: 8px; padding: 1px 6px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: .92em; }
@media (max-width: 900px) {
  .feature, .detail-layout, .trend-grid, .market-board, .archive-item, .meta-row { grid-template-columns: 1fr; }
  .hero h1 { font-size: clamp(34px, 11vw, 46px); line-height: 1.08; letter-spacing: -0.02em; overflow-wrap: anywhere; }
  .hero p { font-size: 16px; overflow-wrap: anywhere; }
  .feature { padding: 20px; }
  .feature-copy h2 { font-size: 30px; }
  .summary-card .claim { font-size: 23px; overflow-wrap: anywhere; }
  .market-sticker summary { grid-template-columns: 42px 1fr; padding: 16px; }
  .sticker-detail { padding: 0 16px 18px 72px; }
  .archive-item .jump { justify-self: start; }
  .toc { position: static; }
  .page { width: min(1120px, calc(100vw - 20px)); padding-top: 24px; }
}
"""
    js = """document.documentElement.dataset.site = 'shanghai-youth-ai-edu';"""
    (assets_dir / "site.css").write_text(css, encoding="utf-8")
    (assets_dir / "site.js").write_text(js, encoding="utf-8")


def write_json_index(path: Path, reports: list[Report]) -> None:
    path.write_text(
        json.dumps(
            [
                {
                    "date": report.date,
                    "title": report.title,
                    "archiveHeadline": report.archive_headline,
                    "archiveSummary": report.archive_summary,
                    "summaryBullets": report.summary_bullets[:3],
                    "detailPath": report.detail_path,
                }
                for report in reports
            ],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def write_homepage(path: Path, reports: list[Report]) -> None:
    latest = reports[0]
    trends = build_trends(reports[:5])
    market_observations = render_market_observations(build_market_observations(), latest.date)
    archive_items = "\n".join(render_archive_item(report) for report in reports)
    trend_cards = "\n".join(
        f"""
        <article class="trend-card">
          <div class="tag">{html.escape(tag)}</div>
          <h3>{html.escape(headline)}</h3>
          <p>{linkify_inline(description)}</p>
        </article>
        """
        for tag, headline, description in trends
    )
    summary_list = "".join(f"<li>{linkify_inline(item)}</li>" for item in latest.summary_bullets[:3])
    body = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>上海青少年 AI 教育情报</title>
  <link rel="stylesheet" href="assets/site.css">
</head>
<body>
  <main class="page">
    <header class="hero">
      <div class="eyebrow">上海青少年 AI 教育情报</div>
      <h1>每天一页<br>上海青少年 AI 教育市场观察</h1>
      <p>持续跟踪上海青少年 AI 教育、英语素质教育、财商与创业表达的市场变化，把每日判断沉淀为可阅读、可归档、可回看的研究型日报站。</p>
    </header>

    <section class="feature">
      <div class="feature-copy">
        <div class="eyebrow">Latest Issue</div>
        <h2>最新一期摘要</h2>
        <p>摘要包含最值得看的判断、趋势和归档，完整正文、机构表、证据链接和渠道说明请进入每天的独立详情页阅读。</p>
        <ol class="bullet-list">{summary_list}</ol>
      </div>
      <aside class="summary-card">
        <div>
          <div class="date">{latest.date}</div>
          <div class="claim">{linkify_inline(latest.archive_headline)}</div>
        </div>
        <a class="cta" href="{latest.detail_path}">查看当日详情页 →</a>
      </aside>
    </section>

    <section class="section">
      <div class="section-head">
        <h2>趋势 / 判断</h2>
        <p>横向汇总最近几天最值得反复看的核心结论。</p>
      </div>
      <div class="trend-grid">{trend_cards}</div>
    </section>

    {market_observations}

    <section class="section">
      <div class="section-head">
        <h2>历史归档</h2>
        <p>按日期浏览，保留各日当时的判断；旧结论请结合最新一期的补证与纠正阅读。</p>
      </div>
      <div class="archive-wrap">{archive_items}</div>
    </section>
  </main>
  <script src="assets/site.js"></script>
</body>
</html>
"""
    path.write_text(body, encoding="utf-8")


def build_trends(reports: list[Report]) -> list[tuple[str, str, str]]:
    all_bullets = [bullet for report in reports for bullet in report.summary_bullets]
    used_bullets: set[str] = set()
    trend_specs = [
        ("市场拥挤度", ["拥挤", "幼少儿英语", "幼儿英语", "英语市场"], "多种英语、科创与项目产品并存；公开供给不能直接证明门店饱和、预算转移或家长付费意愿。"),
        ("产品白地", ["白地", "三融合", "财商"], "AI产品与真实交易已有青少年个案；适龄、可复制的财商判断与英语表达教学仍需逐项核验。"),
        ("竞争演化", ["公共", "结果物", "作品集", "路演", "高客单", "创业", "展示"], "比较可运行程度、用户反馈、财务口径和儿童贡献；招生展示、成交与学习成效是不同证据。"),
    ]
    trends = []
    for tag, keywords, description in trend_specs:
        bullet = pick_bullet(all_bullets, keywords, used_bullets)
        if not bullet:
            trends.append((tag, f"{tag}仍需补证", "最近几期暂无可明确归入此主题的结论，请查看每日详情与来源边界。"))
            continue
        used_bullets.add(bullet)
        report_date = next(report.date for report in reports if bullet in report.summary_bullets)
        trends.append((tag, headline_from_bullet(bullet), f"依据 {report_date} 日报。{description}"))
    return trends


def build_market_observations() -> list[MarketObservation]:
    return [
        MarketObservation(
            label="招生卖点",
            title="英语主课与项目应用需分工",
            brief="小红书家长正横向对比英孚、瑞思、A+，国际园周营标价约三千至三千五。商圈成交与续费仍需验证。",
            detail="12月9日家长求助帖询问英孚、瑞思、A+幼儿园体验并获77条评论；MEINS冬令营标2,980元/周加200元餐费，Melody早鸟3,500元/周起。可比较同一通勤圈及年龄段的实际班位、开口机会和续费，再判断供给压力。",
            use_cases=["招生卖点", "产品开发"],
            actions=[
                "先核对孩子英语水平，再设置一句价值说明或进阶问答。",
                "让英语承载询问需求、解释选择等任务，不承诺点子一定被购买。",
            ],
            evidence=[
                "2026-12-14 小红书12月9日家长对比帖（77评，评论正文未读）、SmartShanghai两家双语园冬令营标价及昂立2027寒假入口。",
                "2026-12-07 益学两档绘本营详情和昂立少儿寒假索引。平台显示状态只作为班位线索。",
                "2026-11-30 分区表复核徐汇17,894人降至16,993人。读取A+官网索引及昂立少儿官网，现班待核。",
                "2026-11-23: 市教委2024及2025学年幼儿园分区表、六品牌公开资料与A+动态官网。",
                "2026-11-16: 英孚、瑞思公开页与A+动态官网；昂立半年报第10页分龄说明已渲染核对。",
                "2026-11-09: 英孚、瑞思、昂立公开页及A+动态官网回读；爱贝403，贝乐仅第三方线索。",
                "2026-11-02: 英孚青少儿与机器人、A+动态官网实际回读；昂立本期沙龙只核官方列表摘要。",
                "2026-10-26: 浏览器回读益学平台科学英语详情及A+官网；瑞思、昂立公开页复核，未取得招生和续费数据。",
                "2026-10-19: A+动态官网、瑞思、英孚国内课程与昂立国际页面复核；未取得本期上海三融合新品课表。",
                "2026-10-12: A+动态官网正文与昂立官方秋季班公告补核；未取得成交或留存数据。",
                "2026-09-28: 英孚、瑞思、昂立页面回读；爱贝访问拒绝，A加仅标题，未确认本期上海三融合新品。",
                "2026-08-31: A加教育集团与维多利亚Arts Plus分开核验，不能合并主体。",
            ],
        ),
        MarketObservation(
            label="课程设计",
            title="低龄创作要看孩子决定什么",
            brief="上海AI冬令营已推AI互动电影游戏，海外学区正严防孩子用AI跳过思考。",
            detail="伯禹教育1月五日营宣传用vibe-coding做互动电影游戏，纽约学区屏蔽AI搜索、得州家长起诉Gemini担心认知外包。幼小试教可用一张纸质报价卡让孩子发现AI的漏算，留存第一次选择和改过的预算。",
            use_cases=["课程设计", "招生卖点"],
            actions=[
                "围绕同一个问题完成第一版、测试、成本取舍和第二版。",
                "分开记录生成的图像、可操作原型与实际使用结果。",
            ],
            evidence=[
                "2026-12-14 小红书伯禹教育12月11日冬令营正文、纽约学区及得州诉讼X/Twitter交叉核验，以及英国2028课改讨论。",
                "2026-12-07 回读杨浦12月3日课堂记录、青浦12月2日赛后报道和教育部11月30日答问。",
                "2026-11-30 虹口区政府11月25日现场记录、徐汇区青少年活动中心11月24日冬令营及附件。",
                "2026-11-23: 11月17日临港赛事现场、20日复旦课例和22日上海海事大学公益研学报道。",
                "2026-11-16: 读取七宝11月12日政府公告及同济附校11月12日教育电视台现场报道；未核活动履约或商业需求。",
                "2026-11-09: 中国儿童中心11月4日官方通知与议程；活动尚未发生，没有报名或联系。",
                "2026-11-02: 上海市政府宝山星益校公告；招生计划不等于已开班，未核财商或英语目标。",
                "2026-10-26: 补读澎湃10月23日现场报道与上海市政府西岸活动页；学生个案、公众展览与付费课程分开。",
                "2026-08-28: 松江区政府发布智期科技AI+STEM暑托班实施报道。",
                "2026-08-31: 日报区分三维创意模型、可运行AI原型与真实交易。",
            ],
        ),
        MarketObservation(
            label="产品白地",
            title="融合机会要经得起反例检验",
            brief="苏州五年级已有AI英语购物展示课。预算比较及取舍环节仍待核。",
            detail="苏州现场可见英语购物对话和即时反馈。香港理财创新赛已把商业思维和AI放在同一个中学项目，英语是可选语言。上海幼小段仍待核财商决策、分层英语问答和改版是否有同一项目的多期交付记录。",
            use_cases=["产品开发", "招生卖点"],
            actions=[
                "竞品逐项核对年龄、原型、用户、财务、英语、迭代与儿童贡献。",
                "不把未检出完整案例写成市场不存在，也不承诺创业收益。",
            ],
            evidence=[
                "2026-12-14 核验伯禹教育AI游戏营、童子营深港澳珠小小CEO研学及上海基金同业公会小太阳公益课；幼小三融合付费闭环仍待核。",
                "2026-12-07 苏州日报12月2日课堂记录、香港教育局1月初赛前的现行日程和细则。",
                "2026-11-30 Big Bang Academy当期分龄、英语和价格的官网课表，以及香港教育局现行赛程。",
                "2026-11-23: 香港理财创新赛官方日程与细则，星火学堂圣诞及寒假两档招生渠道页。",
                "2026-11-16: 香港教育局入口及完整相关PDF页、评审与日程渲染核对；官网将旧PDF报名截止延至11月13日。",
                "2026-11-09: Coinverse目录与详情动态回读、Kidpreneurs运营方课表；均单源，未报名或实测。",
                "2026-11-02: EDUTech Future官网、当期SGInnovate及Maven页面；既往活动入口存在，儿童成果与复购未独立核验。",
                "2026-10-26: Money Smarts with AI运营方完整课程页；未来计划，未注册或实测，不认定上海落地。",
                "2026-10-19: Sparkli官方家庭、常见问题、教师端及LEO校方公开动态；未注册或实测，首发日期未核。",
                "2026-10-12: 读取The Genius Project总览及第5、6课；Orbit现行动态官网回读。内容或招生自述不等于效果。",
                "2026-08-18: 包校与ABS修正广义三融合白地判断。",
                "2026-09-20: 回读AI Programs Lisbon课程正文；课时口径有冲突，交付效果和英语教学目标未核。",
                "2026-09-28: 新发现BBK免费测试招募及详情；初始八周与总测试期三个月须分开，实际运行未核。",
            ],
        ),
        MarketObservation(
            label="转化路径",
            title="半日体验要做低风险闭环",
            brief="试听既要看孩子开口，也要核每次到课的时长、时段和费用。",
            detail="5月上海试听自述关注实际教师、孩子是否轮到开口和屏幕时长。体验日可给每个孩子留一次完整作答，家长同时能看到实物任务、到课分钟和约课条件。",
            use_cases=["课程设计", "招生卖点"],
            actions=[
                "真实参与者先征得同意；老师模拟用户时明确标注角色测试。",
                "明确阶段交付、费用与退出规则；公开儿童影像另行征得授权。",
            ],
            evidence=[
                "2026-12-14 取得12月9日家长三品牌对比主帖正文（评论未抓取），并保留2025年11月早教测评历史价位作参考。",
                "2026-12-07 5月27日上海试听旧帖取得正文。12月5日家长择园讨论只读到标题。",
                "2026-11-30 读到6月17日英孚试听及2025年早教比较旧帖，两则均为个体自述。现行合同与收费待核。",
                "2026-11-23: 当天小红书24篇搜索结果及6篇正文，3篇本期仅有标题，家长正文仍为历史样本。",
                "2026-11-16: 当天24篇小红书搜索结果及6篇正文；4条本期均仅标题，未取得本期独立家长体验正文。",
                "2026-11-09: A+动态官网及当天6篇小红书正文；未取得本期独立家长体验正文。",
                "2026-11-02: A+动态官网及5月25日求助、5月27日试听缓存正文；没有本期独立家长体验。",
                "2026-10-12: A+动态官网补核麦与麦月付与6–8人班额，未取得单校合同或家长本期样本。",
                "2026-10-12补抓: 6月17日英孚及2025年11月早教旧正文已取得，仅是历史个人自述。",
                "2026-09-20: 小红书补读6月英孚体验旧帖，仅作为历史单源；A加当前正文未取得，不沿用付款承诺。",
                "2026-09-28: 补读上海嘉定账号9/22国庆活动宣传，计划10/1–7举行；非已核课程或销量。",
                "2026-08-31: 日报建议用小范围试营验证交付与理解，不宣称已提高转化。",
            ],
        ),
        MarketObservation(
            label="长期班",
            title="长期班检验连续修改能力",
            brief="同一项目跨周修改，换一个条件再观察孩子如何解释。",
            detail="新加坡儿童创业市集有家庭备摊报道，个案里孩子制作、家长试用协助。小小CEO长期班隔周换读者或价格，测试孩子能否独立改预算。家庭方案先分清家长提供场景、孩子做决定和教师反馈各需多少时间。",
            use_cases=["产品开发", "课程设计"],
            actions=[
                "保留同一项目两版原型和一个月后的真实反馈。",
                "按年龄与英语水平设置不同输出，记录教师和AI帮助的部分。",
            ],
            evidence=[
                "2026-12-14 读取桔灯LUMI 12月1日五日营完整日程与12月4日招募正文，12月14日一期开营后待回收学员改版记录。",
                "2026-12-07 回读新加坡市集计划和12月6日家庭备摊报道，以及YAI成人操作、孩子选择的活动包。",
                "2026-11-30 新加坡儿童创业市集官方流程，桔灯LUMI 11月24日公开五日营方案。课堂效果与工时均待实测。",
                "2026-11-23: Hong Kong Momtrepreneurs五组家庭免费试点方案与后续支持说明。",
                "2026-11-16: 同济附校课堂报道与Money Smarts现行意向页；跨周产品与工时记录为待试教建议。",
                "2026-11-09: 首次读取Vantage预印本全文与方法；对照也可用通用AI，能力前后测未进入分析。",
                "2026-11-02: 交大10月29日校方新闻和详细简章；非学历项目与本科招生无关，食宿不含在研修费内。",
                "2026-10-26: Digital Camp拟10月31日开课的计划页；八周标题含可选第八次，实际开班未核。",
                "2026-10-19: 当日OpenCLI缓存读到小码王旧营正文；招生计划不等于已完成交付。",
                "2026-09-28: CONNECTED MENA分龄课程与师训框架回读，仅作方案参照；BBK家长控制尚未实测。",
                "2026-08-24: 日报记录上海开发者成长中心的连续成长方向。",
                "2026-08-31: 复核Technovation分龄提交与原创贡献要求，仅作方法参照。",
            ],
        ),
        MarketObservation(
            label="差异化",
            title="付费价值要落到实际交付",
            brief="上海住宿创业营已宣传预演改稿和结营家长会。公开价格与报名年龄有冲突。",
            detail="隽泰上海场拟于1月26–31日开营，青舰执行页和销售渠道见15,800元与16,800元等报价。樱桃图书馆可先验证每户复盘所需的指导工时、营后反馈次数以及孩子独立完成的步骤。",
            use_cases=["产品开发", "招生卖点"],
            actions=[
                "分列收入、工具与推广成本、退款、渠道来源及成人帮助；成交额不等于全成本利润。",
                "比较孩子为何改、如何解释，不比较谁的家长带来更多订单。",
            ],
            evidence=[
                "2026-12-14 补入SmartShanghai双语冬令营3,000–3,700元/周锚点及Common Sense家长共测建议；实际工时与付费转化待核。",
                "2026-12-07 回读隽泰执行方与销售页面，公开标价及分龄口径不一致，成班及结营跟进待核。",
                "2026-11-30 星火圣诞档页面的收费段、徐汇五日营附件和Big Bang Academy两日营原价。",
                "2026-11-23: 星火圣诞档招生渠道页与淡滨尼官方活动页，均为公开报价。",
                "2026-11-16: 七宝公益公告、同济附校课堂报道；付费价值与成本核算为本日报的产品测试建议。",
                "2026-08-21及25: 杭州网现场与赛后报道提供产品演示、用户迟疑及计分规则。",
                "2026-08-27: 杭州市政府英文站转述报道交代母亲直播与短视频渠道。",
            ],
        ),
    ]


def render_market_observations(observations: list[MarketObservation], as_of_date: str) -> str:
    items = "\n".join(
        render_market_observation(observation, index)
        for index, observation in enumerate(observations, start=1)
    )
    return f"""
    <section class="section market-section" id="market-observations">
      <div class="section-head">
        <h2>市场观察</h2>
        <p>截至{html.escape(as_of_date)}的证据与待验证产品建议；招生应用前仍需核对实际交付。</p>
      </div>
      <div class="market-board">{items}</div>
    </section>
    """.strip()


def render_market_observation(observation: MarketObservation, index: int) -> str:
    application = "可落地动作：" + join_inline_items(observation.actions)
    evidence = "日报依据：" + join_inline_items(observation.evidence)
    return f"""
    <details class="market-sticker">
      <summary>
        <span class="sticker-number">{index:02d}</span>
        <span class="sticker-copy">
          <span class="sticker-category">{html.escape(observation.label)}</span>
          <strong>{html.escape(observation.title)}</strong>
          <span>{html.escape(observation.brief)}</span>
        </span>
      </summary>
      <div class="sticker-detail">
        <p>{linkify_inline(observation.detail)}</p>
        <div class="sticker-application">{linkify_inline(application)}<br>{linkify_inline(evidence)}</div>
      </div>
    </details>
    """.strip()


def join_inline_items(items: list[str]) -> str:
    clean_items = [item.rstrip("。；; ") for item in items]
    return "；".join(clean_items) + "。"


def pick_bullet(bullets: list[str], keywords: list[str], used_bullets: set[str] | None = None) -> str:
    used_bullets = used_bullets or set()
    for bullet in bullets:
        # Classify the claim itself, not a later qualification such as “没有英语教学证据”.
        claim = bullet.split("。", 1)[0]
        if bullet not in used_bullets and any(keyword in claim for keyword in keywords):
            return bullet
    return ""


def render_archive_item(report: Report) -> str:
    return f"""
    <article class="archive-item">
      <strong>{report.date}</strong>
      <div>
        <div class="headline">{linkify_inline(report.archive_headline)}</div>
        <p>{linkify_inline(report.archive_summary)}</p>
      </div>
      <a class="jump" href="{report.detail_path}">阅读全文</a>
    </article>
    """.strip()


def write_detail_pages(root: Path, reports: list[Report]) -> None:
    for index, report in enumerate(reports):
        prev_report = reports[index - 1] if index > 0 else None
        next_report = reports[index + 1] if index + 1 < len(reports) else None
        html_text = render_detail_page(report, prev_report, next_report)
        (root / report.detail_path).write_text(html_text, encoding="utf-8")


def render_detail_page(report: Report, prev_report: Report | None, next_report: Report | None) -> str:
    toc_items = "".join(
        f'<li><a href="#{section_id(title)}">{html.escape(title)}</a></li>'
        for title in report.sections
    )
    sections_html = "\n".join(render_section(title, content) for title, content in report.sections.items())
    prev_link = f'<a href="{Path(prev_report.detail_path).name}">← {prev_report.date}</a>' if prev_report else "<span></span>"
    next_link = f'<a href="{Path(next_report.detail_path).name}">{next_report.date} →</a>' if next_report else "<span></span>"
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(report.title)}</title>
  <link rel="stylesheet" href="../assets/site.css">
</head>
<body>
  <main class="page">
    <header class="hero detail-hero">
      <div class="eyebrow"><a href="../index.html">返回首页</a></div>
      <h1>{html.escape(report.title)}</h1>
      <p>完整保留当日判断、机构观察、课程线索、启发与来源说明。</p>
    </header>

    <div class="detail-layout">
      <aside class="toc">
        <h3>章节导航</h3>
        <ul>{toc_items}</ul>
      </aside>
      <article class="detail-card">
        {sections_html}
        <div class="footer-nav">{prev_link}{next_link}</div>
        <p class="small-note">原始 Markdown 档案：{html.escape(report.source_path)}</p>
      </article>
    </div>
  </main>
  <script src="../assets/site.js"></script>
</body>
</html>
"""


def render_section(title: str, content: str) -> str:
    if title == "机构与课程表":
        inner = render_catalog_section(content)
    else:
        inner = render_generic_section(content)
    return f'<section id="{section_id(title)}"><h2>{html.escape(title)}</h2>{inner}</section>'


def render_catalog_section(content: str) -> str:
    table_html = render_markdown_table(content)
    if table_html:
        # Keep the source caveats before/after a Markdown table in the web edition.
        table_start = content.find(next(line for line in content.splitlines() if line.strip().startswith("|")))
        before_table = content[:table_start].strip()
        after_table = "\n".join(
            line for line in content[table_start:].splitlines()
            if not (line.strip().startswith("|") and line.strip().endswith("|"))
        ).strip()
        return render_generic_section(before_table) + table_html + render_generic_section(after_table)
    blocks = split_numbered_blocks(content)
    if not blocks:
        return render_generic_section(content)
    rendered = []
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        heading = re.sub(r"^\d+\.\s*", "", lines[0])
        pairs = []
        extra = []
        pending_key: str | None = None
        for line in lines[1:]:
            if line.startswith("http://") or line.startswith("https://"):
                if pending_key is not None:
                    pairs.append((pending_key, line))
                else:
                    extra.append(line)
                continue
            normalized = line.replace("：", ":")
            if ":" in normalized:
                key, value = normalized.split(":", 1)
                key = key.strip()
                value = value.strip()
                pending_key = key
                if value:
                    pairs.append((key, value))
            else:
                extra.append(line)
        meta = "".join(
            f'<div class="meta-row"><dt>{html.escape(key)}</dt><dd>{linkify_inline(value)}</dd></div>'
            for key, value in pairs
        )
        extra_html = "".join(f"<p>{linkify_inline(line)}</p>" for line in extra)
        rendered.append(
            f'<article class="entry-card"><h4>{linkify_inline(heading)}</h4><dl class="meta-list">{meta}</dl>{extra_html}</article>'
        )
    return "".join(rendered)


def render_generic_section(content: str) -> str:
    blocks = split_blocks(content)
    rendered = []
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        if all(re.match(r"^\d+\.\s+.+$", line) for line in lines):
            items = "".join(f"<li>{linkify_inline(re.sub(r'^\d+\.\s*', '', line))}</li>" for line in lines)
            rendered.append(f"<ol>{items}</ol>")
            continue
        if all(re.match(r"^[-*]\s+.+$", line) for line in lines):
            items = "".join(f"<li>{linkify_inline(re.sub(r'^[-*]\s*', '', line))}</li>" for line in lines)
            rendered.append(f"<ul>{items}</ul>")
            continue
        rendered.append("".join(f"<p>{linkify_inline(line)}</p>" for line in lines))
    return "".join(rendered)


def render_markdown_table(content: str) -> str:
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    table_lines = [line for line in lines if line.startswith("|") and line.endswith("|")]
    if len(table_lines) < 2:
        return ""
    headers = [cell.strip() for cell in table_lines[0].strip("|").split("|")]
    rows = []
    for line in table_lines[2:]:
        rows.append([cell.strip() for cell in line.strip("|").split("|")])
    thead = "".join(f"<th>{linkify_inline(header)}</th>" for header in headers)
    tbody = "".join(
        "<tr>" + "".join(f"<td>{linkify_inline(cell)}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return f'<div class="table-wrap"><table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table></div>'


def split_blocks(content: str) -> list[str]:
    return [block.strip() for block in re.split(r"\n\s*\n", content.strip()) if block.strip()]


def split_numbered_blocks(content: str) -> list[str]:
    blocks: list[list[str]] = []
    current: list[str] = []
    for raw_line in content.splitlines():
        line = raw_line.rstrip()
        if re.match(r"^\d+\.\s+", line.strip()):
            if current:
                blocks.append(current)
            current = [line]
        elif current:
            current.append(line)
    if current:
        blocks.append(current)
    return ["\n".join(block).strip() for block in blocks]


def linkify_inline(text: str) -> str:
    token_pattern = re.compile(
        r"`[^`]+`|\[[^\]]+\]\(https?://[^\s)]+\)|https?://[^\s<>]+"
    )
    trailing_url_punctuation = ".,;:!?，。；：！？、）)]}》】"
    rendered: list[str] = []
    cursor = 0

    for match in token_pattern.finditer(text):
        rendered.append(html.escape(text[cursor : match.start()]))
        token = match.group(0)

        if token.startswith("`"):
            rendered.append(f"<code>{html.escape(token[1:-1])}</code>")
        elif token.startswith("["):
            markdown_match = re.fullmatch(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", token)
            if markdown_match is None:
                rendered.append(html.escape(token))
            else:
                label, url = markdown_match.groups()
                rendered.append(
                    f'<a href="{html.escape(url, quote=True)}">{html.escape(label)}</a>'
                )
        else:
            url = token.rstrip(trailing_url_punctuation)
            punctuation = token[len(url) :]
            if url:
                safe_url = html.escape(url, quote=True)
                rendered.append(f'<a href="{safe_url}">{safe_url}</a>')
            rendered.append(html.escape(punctuation))

        cursor = match.end()

    rendered.append(html.escape(text[cursor:]))
    return "".join(rendered)


def section_id(title: str) -> str:
    title = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", title).strip("-").lower()
    return title or "section"


def headline_from_bullet(text: str, limit: int = 44) -> str:
    # Source URL punctuation must not become the headline separator.
    text = re.sub(r"\[([^\]]+)\]\(https?://[^\s)]+\)", r"\1", text)
    text = re.sub(r"https?://[^\s，。；）)]+", "", text)
    # A reporting-window prefix is metadata, not a meaningful headline.
    text = re.sub(
        r"^\d{1,2}\s*月\s*\d{1,2}(?:\s*[–—~～至-]\s*(?:\d{1,2}\s*月\s*)?\d{1,2})?\s*日[，,:：]\s*",
        "",
        text,
    )
    colon = "：" if "：" in text else ":" if ":" in text else ""
    if colon and text.startswith("今天"):
        tail = text.split(colon, 1)[1].strip()
        for tail_sep in ("。", "；", "，"):
            tail_head = tail.split(tail_sep, 1)[0].strip()
            if 8 <= len(tail_head) <= limit:
                return tail_head + (tail_sep if tail_sep in ("。", "；") else "")
    for sep in ("。", "；", "，", ":"):
        head = text.split(sep, 1)[0].strip()
        if 8 <= len(head) <= limit and not (head.startswith("今天") and len(head) < 14):
            return head + (sep if sep in ("。", "；") else "")
        if sep == ":" and ":" in text and len(head) < 14:
            tail = text.split(sep, 1)[1].strip()
            for tail_sep in ("。", "；", "，"):
                tail_head = tail.split(tail_sep, 1)[0].strip()
                if 8 <= len(tail_head) <= limit:
                    return tail_head + (tail_sep if tail_sep in ("。", "；") else "")
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def main() -> int:
    root = Path.cwd()
    build_site(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
