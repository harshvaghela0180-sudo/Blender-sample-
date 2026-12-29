import argparse
import asyncio
import math
import os
import subprocess
import wave
import numpy as np

SR = 44100
DUR = 15.0

VO_TEXT = (
    "अम्मा ने मेरे कान में कहा... पलक मत झपकाना। "
    "उसने जलता दीया मेरी आँखों के पास किया... एक... दो... तीन... आँसू गिर गया। "
    "तब समझ आया... मैं भी इंसान नहीं रहा।"
)

# Timestamped bold Devanagari subtitles synced to the 3 Blender shots!
SUBTITLES = [
    (0.3, 4.8, "अम्मा ने कान में कहा—\n{\\c&H00D4FF&}“पलक मत झपकाना...”"),
    (5.2, 9.8, "उसने जलता दीया आँखों के पास किया...\n{\\c&H00D4FF&}एक... दो... तीन... आँसू गिर गया।"),
    (10.3, 14.7, "तब समझ आया...\n{\\c&H0044FF&}मैं भी कब का इंसान नहीं रहा।"),
]


def write_wav(path, stereo_float):
    data = np.clip(stereo_float, -1.0, 1.0)
    pcm = (data * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def synthesize_horror_sfx_bgm(out_wav):
    """Generates a 15-second procedural cinema horror BGM + heartbeat + riser + jumpscare sting."""
    n = int(SR * DUR)
    t = np.linspace(0, DUR, n, endpoint=False, dtype=np.float32)

    # 1. Deep eerie sub-bass horror drone (46Hz + detuned 47.3Hz)
    drone = (
        0.18 * np.sin(2 * np.pi * 46.2 * t)
        + 0.14 * np.sin(2 * np.pi * 47.4 * t)
        + 0.06 * np.sin(2 * np.pi * 92.4 * t)
    )
    # Slow breathing envelope
    drone *= (0.75 + 0.25 * np.sin(2 * np.pi * 0.22 * t))

    # 2. Heartbeat thumps during Diya Test (5.5s, 6.8s, 8.1s, 9.2s)
    sfx = np.zeros(n, dtype=np.float32)
    for beat_t in (5.5, 6.8, 8.1, 9.2):
        for off, f0, amp in ((0.0, 74.0, 0.55), (0.22, 58.0, 0.38)):
            idx = int((beat_t + off) * SR)
            blen = int(0.22 * SR)
            if idx + blen < n:
                bt = np.linspace(0, 0.22, blen, dtype=np.float32)
                env = np.exp(-bt * 16.0) * np.minimum(1.0, bt * 80.0)
                freq = f0 * np.exp(-bt * 4.5)
                sfx[idx:idx + blen] += amp * env * np.sin(2 * np.pi * np.cumsum(freq) / SR)

    # 3. Tension riser (8.5s -> 10.2s) + Pishach Eye Ignition Sting at 10.2s!
    r_idx = int(8.5 * SR)
    r_len = int(1.8 * SR)
    rt = np.linspace(0, 1.8, r_len, dtype=np.float32)
    rfreq = 180.0 + 480.0 * (rt / 1.8) ** 2
    sfx[r_idx:r_idx + r_len] += 0.22 * (rt / 1.8) ** 1.6 * np.sin(2 * np.pi * np.cumsum(rfreq) / SR)

    s_idx = int(10.25 * SR)
    s_len = int(2.6 * SR)
    if s_idx + s_len < n:
        st = np.linspace(0, 2.6, s_len, dtype=np.float32)
        env = np.exp(-st * 1.45) * np.minimum(1.0, st * 45.0)
        sting = (
            0.32 * np.sin(2 * np.pi * 520 * st)
            + 0.26 * np.sin(2 * np.pi * 552 * st)  # dissonant horror tritone/minor 2nd!
            + 0.20 * np.sin(2 * np.pi * 738 * st)
            + 0.40 * np.sin(2 * np.pi * 55 * np.exp(-st * 1.2) * st)
        )
        sfx[s_idx:s_idx + s_len] += 0.55 * env * sting

    # Subtle fade-out at end
    fade = np.ones(n, dtype=np.float32)
    fade[-int(0.8 * SR):] = np.linspace(1.0, 0.0, int(0.8 * SR), dtype=np.float32)
    mix = (drone + sfx) * fade
    stereo = np.stack([mix, mix * 0.98], axis=1)
    write_wav(out_wav, stereo)


async def generate_hindi_vo(out_mp3):
    try:
        import edge_tts
        comm = edge_tts.Communicate(VO_TEXT, voice="hi-IN-MadhurNeural", rate="-10%", pitch="-8Hz")
        await comm.save(out_mp3)
        return os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000
    except Exception as e:
        print("edge-tts unavailable, proceeding with horror SFX/BGM only:", e)
        return False


def write_ass_subtitles(ass_path):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Horror,Noto Sans Devanagari,64,&H00FFFFFF,&H0000D4FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,5,3,2,60,60,300,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def fmt(sec):
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = sec % 60
        return f"{h}:{m:02d}:{s:05.2f}"

    lines = [header]
    for s, e, txt in SUBTITLES:
        clean_txt = txt.replace("\n", "\\N")
        lines.append(f"Dialogue: 0,{fmt(s)},{fmt(e)},Horror,,0,0,0,,{clean_txt}\n")
    with open(ass_path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--frames", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()

    bgm_wav = "/tmp/horror_bgm_sfx.wav"
    vo_mp3 = "/tmp/hindi_vo.mp3"
    ass_file = "/tmp/captions.ass"

    print("1/3 Synthesizing procedural horror BGM + SFX...")
    synthesize_horror_sfx_bgm(bgm_wav)

    print("2/3 Generating deep Hindi horror voiceover...")
    has_vo = asyncio.run(generate_hindi_vo(vo_mp3))

    write_ass_subtitles(ass_file)

    print("3/3 Merging 360 Blender 3D frames + Audio + Hindi Captions via FFmpeg...")
    frame_pattern = os.path.join(args.frames, "frame_%04d.png")
    if has_vo:
        cmd = [
            "ffmpeg", "-y",
            "-framerate", "24", "-i", frame_pattern,
            "-i", bgm_wav,
            "-i", vo_mp3,
            "-filter_complex",
            "[1:a]volume=0.85[bgm];[2:a]volume=1.35,aresample=44100[vo];[bgm][vo]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-vf", f"ass={ass_file}",
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            args.out
        ]
    else:
        cmd = [
            "ffmpeg", "-y",
            "-framerate", "24", "-i", frame_pattern,
            "-i", bgm_wav,
            "-vf", f"ass={ass_file}",
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            args.out
        ]
    subprocess.run(cmd, check=True)
    print("SUCCESS! Final 3D Horror Sample saved to:", args.out)


if __name__ == "__main__":
    main()
