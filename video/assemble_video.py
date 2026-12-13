from __future__ import annotations

import json
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
PROJ = ROOT / "bidaudit-ai"
VID_DIR = PROJ / "video"
AUDIO_DIR = VID_DIR / "audio"
SLIDES_DIR = VID_DIR / "slides_1080p"
FRAMES_DIR = VID_DIR / "frames"
WORK_DIR = VID_DIR / "build_tmp"
WORK_DIR.mkdir(parents=True, exist_ok=True)

OUT_MP4 = ROOT / "【赛题1-加分项】BidAudit_AI_完整演示讲解视频_1080p.mp4"
OUT_SRT = ROOT / "【赛题1-加分项】BidAudit_AI_演示视频字幕.srt"
OUT_SCRIPT = PROJ / "docs" / "02_演示视频逐字讲解稿.md"

W, H = 1920, 1080
PAD_SEC = 0.40  # breathing pause after each voiceover segment

# Map each audio segment id -> list of (image_path, fraction_of_segment_duration)
VISUAL_PLAN: dict[str, list[tuple[Path, float]]] = {
    "s01": [(SLIDES_DIR / "slide-01.png", 1.0)],
    "s02": [(SLIDES_DIR / "slide-02.png", 1.0)],
    "s03": [(SLIDES_DIR / "slide-03.png", 1.0)],
    "s04": [(SLIDES_DIR / "slide-04.png", 0.52), (SLIDES_DIR / "slide-05.png", 0.48)],
    "s05": [(SLIDES_DIR / "slide-11.png", 0.30), (FRAMES_DIR / "ui_cloud_01_full.png", 0.70)],
    "s06": [(FRAMES_DIR / "ui_cloud_02_ledger.png", 1.0)],
    "s07": [(FRAMES_DIR / "ui_cloud_01_full.png", 0.50), (SLIDES_DIR / "slide-12.png", 0.50)],
    "s08": [(FRAMES_DIR / "ui_cloud_03_report.png", 1.0)],
    "s09": [(SLIDES_DIR / "slide-07.png", 0.42), (SLIDES_DIR / "slide-08.png", 0.58)],
    "s10": [(SLIDES_DIR / "slide-09.png", 1.0)],
    "s11": [(SLIDES_DIR / "slide-10.png", 0.52), (SLIDES_DIR / "slide-12.png", 0.48)],
    "s12": [(SLIDES_DIR / "slide-13.png", 1.0)],
}


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for p in [
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
    ]:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def render_subtitled_frame(src_img: Path, subtitle: str, chapter: str, out_img: Path) -> None:
    # Reserve a dedicated 84px dark cinema subtitle bar at the bottom so subtitles NEVER cover any PPT footer or UI content
    bar_h = 84
    view_h = H - bar_h
    canvas = Image.new("RGB", (W, H), (15, 23, 42))

    src = Image.open(src_img).convert("RGB")
    scale = min(W / src.width, view_h / src.height)
    nw, nh = int(round(src.width * scale)), int(round(src.height * scale))
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    ox = (W - nw) // 2
    oy = (view_h - nh) // 2
    canvas.paste(resized, (ox, oy))

    draw = ImageDraw.Draw(canvas)
    # Subtle divider line above subtitle bar
    draw.line([(0, view_h), (W, view_h)], fill=(51, 65, 85), width=2)

    font_tag = load_font(19)
    ch_text = f"● {chapter}"
    cb = draw.textbbox((0, 0), ch_text, font=font_tag)
    cw, ch = cb[2] - cb[0], cb[3] - cb[1]
    pill_x1 = 36
    pill_y1 = view_h + (bar_h - (ch + 16)) // 2
    pill_x2 = pill_x1 + cw + 26
    pill_y2 = pill_y1 + ch + 16
    draw.rounded_rectangle([pill_x1, pill_y1, pill_x2, pill_y2], radius=12, fill=(30, 41, 59), outline=(56, 189, 248), width=1)
    draw.text((pill_x1 + 13, pill_y1 + 7), ch_text, font=font_tag, fill=(125, 211, 252))

    # Fit subtitle cleanly into the remaining width of the bottom cinema bar
    sub_left = pill_x2 + 28
    sub_right = W - 36
    avail_w = sub_right - sub_left
    font_sub = load_font(26)
    lines = textwrap.wrap(subtitle, width=58)
    if len(lines) > 2:
        font_sub = load_font(22)
        lines = textwrap.wrap(subtitle, width=68)

    line_metrics = []
    for ln in lines:
        bb = draw.textbbox((0, 0), ln, font=font_sub)
        line_metrics.append((ln, bb[2] - bb[0], bb[3] - bb[1]))

    line_gap = 6
    total_h = sum(m[2] for m in line_metrics) + line_gap * max(0, len(line_metrics) - 1)
    cur_y = view_h + (bar_h - total_h) // 2 - 2
    for ln, lw, lh in line_metrics:
        tx = sub_left + max(0, (avail_w - lw) // 2)
        draw.text((tx, cur_y), ln, font=font_sub, fill=(248, 250, 252))
        cur_y += lh + line_gap

    canvas.save(out_img, "PNG", optimize=True)


def fmt_srt_time(sec: float) -> str:
    ms = int(round(sec * 1000))
    hrs, rem = divmod(ms, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, msec = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{msec:03d}"


def main() -> None:
    manifest = json.loads((AUDIO_DIR / "manifest.json").read_text(encoding="utf-8"))

    # Clean old build_tmp
    for f in WORK_DIR.glob("*"):
        f.unlink()

    clip_paths: list[Path] = []
    srt_entries: list[str] = []
    script_md = ["# BidAudit AI 演示视频逐字讲解稿（4.5 分钟 Full HD 完整版）\n"]
    cursor = 0.0

    for idx, seg in enumerate(manifest, start=1):
        sid = seg["id"]
        title = seg["title"]
        dur = float(seg["duration"])
        seg_total = dur + PAD_SEC
        mp3_path = AUDIO_DIR / seg["file"]
        plan = VISUAL_PLAN[sid]

        # Write SRT & narration markdown
        srt_entries.append(
            f"{idx}\n{fmt_srt_time(cursor)} --> {fmt_srt_time(cursor + dur)}\n{seg['subtitle']}\n"
        )
        script_md.append(
            f"## {idx:02d}. {title}（{fmt_srt_time(cursor)[:8]} ~ {fmt_srt_time(cursor + dur)[:8]}，{dur:.1f}s）\n"
            f"- **画面字幕**：{seg['subtitle']}\n"
            f"- **完整旁白**：{seg['text']}\n"
        )
        cursor += seg_total

        # Render subtitled frame(s) for this segment
        sub_clips: list[Path] = []
        for sub_i, (img_path, frac) in enumerate(plan):
            sub_dur = round(seg_total * frac, 3)
            frame_png = WORK_DIR / f"{sid}_f{sub_i}.png"
            render_subtitled_frame(img_path, seg["subtitle"], title, frame_png)
            sub_vid = WORK_DIR / f"{sid}_v{sub_i}.mp4"
            # Subtle fade-in/out on clip edges for polished pacing
            fade_out_start = max(0.0, sub_dur - 0.25)
            vf = f"scale={W}:{H},format=yuv420p,fade=t=in:st=0:d=0.25,fade=t=out:st={fade_out_start:.3f}:d=0.25"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-loop", "1", "-t", f"{sub_dur:.3f}", "-i", str(frame_png),
                    "-vf", vf,
                    "-r", "30", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                    "-pix_fmt", "yuv420p", str(sub_vid),
                ],
                check=True,
            )
            sub_clips.append(sub_vid)

        # Concat visual sub-clips if multiple
        if len(sub_clips) == 1:
            vis_mp4 = sub_clips[0]
        else:
            list_file = WORK_DIR / f"{sid}_vis.txt"
            list_file.write_text("\n".join(f"file '{p}'" for p in sub_clips), encoding="utf-8")
            vis_mp4 = WORK_DIR / f"{sid}_vis_merged.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(vis_mp4)],
                check=True,
            )

        # Pad audio with PAD_SEC silence and mux with video
        seg_mp4 = WORK_DIR / f"{sid}_final.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(vis_mp4),
                "-i", str(mp3_path),
                "-filter_complex", f"[1:a]apad=pad_dur={PAD_SEC:.2f},aresample=48000[aout]",
                "-map", "0:v:0", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-shortest", str(seg_mp4),
            ],
            check=True,
        )
        clip_paths.append(seg_mp4)
        print(f"Built segment {sid} ({title}): {seg_total:.2f}s")

    # Concatenate all 12 segments into final 1080p MP4
    master_list = WORK_DIR / "master_concat.txt"
    master_list.write_text("\n".join(f"file '{p}'" for p in clip_paths), encoding="utf-8")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(master_list),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        check=True,
    )

    OUT_SRT.write_text("\n".join(srt_entries), encoding="utf-8")
    OUT_SCRIPT.write_text("\n".join(script_md), encoding="utf-8")

    # Verify final output via ffprobe
    probe = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size:stream=codec_name,width,height",
            "-of", "json", str(OUT_MP4),
        ],
        text=True,
    )
    info = json.loads(probe)
    dur_final = float(info["format"]["duration"])
    size_mb = int(info["format"]["size"]) / (1024 * 1024)
    print(f"\n=== FINAL VIDEO READY ===")
    print(f"File: {OUT_MP4}")
    print(f"Duration: {dur_final:.2f}s ({dur_final/60:.2f} min) | Size: {size_mb:.2f} MB")
    print(f"Streams: {info['streams']}")


if __name__ == "__main__":
    main()
