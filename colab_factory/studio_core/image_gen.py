"""Tạo ảnh minh họa POV tối giản bằng SDXL-Lightning (4-step FP16 vừa khít Colab Free T4) & Dựng Thumbnail Pillow."""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .colab_env import find_font, free_vram, staged_output


DEFAULT_HORROR_STYLE = (
    "first-person POV, moody Vietnamese night atmosphere, dim flickering fluorescent and tungsten light, "
    "wet concrete texture, realistic dark cinematic photography, deep shadows, subtle mist, 35mm grain, "
    "no close-up faces, no text, no watermark"
)
DEFAULT_HORROR_NEG = (
    "bright daylight, cheerful, cartoon, anime, close-up face portrait, deformed hands, "
    "text, watermark, logo, blurry, low quality"
)


class SDXLLightningGenerator:
    """Chạy SDXL-Lightning 4-step FP16 (~7–9GB VRAM, <8GB RAM — rất an toàn trên Colab Free T4)."""

    def __init__(self, width: int = 1024, height: int = 576) -> None:
        import torch
        from diffusers import EulerDiscreteScheduler, StableDiffusionXLPipeline, UNet2DConditionModel  # type: ignore
        from huggingface_hub import hf_hub_download  # type: ignore
        from safetensors.torch import load_file  # type: ignore

        self.width = width
        self.height = height
        base = "stabilityai/stable-diffusion-xl-base-1.0"
        repo = "ByteDance/SDXL-Lightning"
        ckpt = "sdxl_lightning_4step_unet.safetensors"

        print("[IMG] Đang nạp SDXL-Lightning 4-step (FP16, chế độ tiết kiệm RAM cho Colab Free T4)...")
        free_vram("Pre-SDXL")
        ckpt_path = hf_hub_download(repo, ckpt)
        unet_config = UNet2DConditionModel.load_config(base, subfolder="unet")
        # Khởi tạo khung UNet trên meta device (0 byte CPU RAM) rồi gán thẳng trọng số FP16 lên GPU
        # để tránh lỗi tràn 12.7GB RAM hệ thống trên Colab Free (from_config mặc định cấp phát ~10.3GB FP32 trên CPU).
        with torch.device("meta"):
            unet = UNet2DConditionModel.from_config(unet_config)
        state_dict = load_file(ckpt_path, device="cuda")
        unet.load_state_dict(state_dict, assign=True)
        del state_dict
        free_vram("SDXL-UNet")
        for name, buf in list(unet.named_buffers()):
            if getattr(buf, "is_meta", False):
                parts = name.split(".")
                mod = unet
                for part in parts[:-1]:
                    mod = getattr(mod, part)
                setattr(mod, parts[-1], torch.zeros(buf.shape, dtype=torch.float16, device="cuda"))
        unet = unet.to(device="cuda", dtype=torch.float16)

        self.pipe = StableDiffusionXLPipeline.from_pretrained(
            base,
            unet=unet,
            torch_dtype=torch.float16,
            variant="fp16",
            use_safetensors=True,
            low_cpu_mem_usage=True,
        ).to("cuda")
        self.pipe.scheduler = EulerDiscreteScheduler.from_config(
            self.pipe.scheduler.config, timestep_spacing="trailing"
        )
        self.pipe.enable_attention_slicing()
        self.pipe.enable_vae_slicing()
        self.pipe.enable_vae_tiling()
        print("[IMG] ✓ SDXL-Lightning sẵn sàng!")

    def generate(
        self,
        prompt: str,
        out_path: Path,
        style_suffix: str = DEFAULT_HORROR_STYLE,
        negative_prompt: str = DEFAULT_HORROR_NEG,
        seed: int = 42,
        skip_existing: bool = True,
    ) -> Path:
        import torch

        out_path.parent.mkdir(parents=True, exist_ok=True)
        if skip_existing and out_path.exists() and out_path.stat().st_size > 5000:
            print(f"[IMG] Dùng ảnh có sẵn (checkpoint / ảnh tự tải): {out_path.name}")
            return out_path

        full_prompt = f"{prompt.strip()}, {style_suffix}" if style_suffix else prompt.strip()
        gen = torch.Generator(device="cuda").manual_seed(seed)
        image = self.pipe(
            prompt=full_prompt,
            negative_prompt=negative_prompt,
            width=self.width,
            height=self.height,
            num_inference_steps=4,
            guidance_scale=0.0,
            generator=gen,
        ).images[0]

        # Upscale sắc nét về đúng 1280x720 (HD 16:9) để dựng video & thumbnail đẹp
        if image.size != (1280, 720):
            from PIL import Image
            image = image.resize((1280, 720), Image.Resampling.LANCZOS)
        with staged_output(out_path, kind="image") as staged_img:
            image.save(str(staged_img), quality=95)
        print(f"[IMG] ✓ Đã tạo ảnh: {out_path.name}")
        return out_path

    def close(self) -> None:
        del self.pipe
        free_vram("SDXL-Lightning")


_FALLBACK_REF_CACHE: Dict[Tuple[int, int, int], Tuple[str, object]] = {}


def _render_fallback_dark_bg_image(accent_rgb: Tuple[int, int, int] = (28, 36, 48)):
    from PIL import Image, ImageDraw

    w, h = 1280, 720
    img = Image.new("RGB", (w, h), (8, 10, 14))
    draw = ImageDraw.Draw(img)
    cx, cy = w // 2, h // 2
    for r in range(650, 20, -10):
        t = 1.0 - (r / 650.0)
        col = tuple(int(8 + c * t * 0.85) for c in accent_rgb)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)
    return img


def is_default_fallback_image(
    path: str | Path,
    accent_rgb: Tuple[int, int, int] = (28, 36, 48),
) -> bool:
    """Kiểm tra chính xác file ảnh có phải ảnh nền tối fallback mặc định (không phải ảnh thủ công) hay không."""
    import hashlib
    import io
    from PIL import Image, ImageChops

    p = Path(path)
    if not p.exists() or not p.is_file():
        return False

    key = tuple(int(c) for c in accent_rgb)
    cached = _FALLBACK_REF_CACHE.get(key)
    if cached is None:
        ref_img = _render_fallback_dark_bg_image(key)
        buf = io.BytesIO()
        ref_img.save(buf, format="PNG")
        ref_sha = hashlib.sha256(buf.getvalue()).hexdigest()
        _FALLBACK_REF_CACHE[key] = (ref_sha, ref_img)
        cached = (ref_sha, ref_img)

    ref_sha, ref_img = cached
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    if h == ref_sha:
        return True
    try:
        with Image.open(p) as img:
            if img.size != ref_img.size:
                return False
            diff = ImageChops.difference(img.convert("RGB"), ref_img)
            return diff.getbbox() is None
    except Exception:
        return False


def find_custom_image_with_stem(folder: Path, stem: str) -> Optional[Path]:
    """Tìm ảnh thủ công theo stem hỗ trợ đủ .png/.jpg/.jpeg/.webp."""
    if not folder.exists():
        return None
    for ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        cand = folder / f"{stem}{ext}"
        if cand.exists() and cand.is_file():
            return cand
    return None


def prepare_custom_scene_images(
    scenes_dir: Path,
    scene_ids: List[str],
    target_size: Tuple[int, int] = (1280, 720),
) -> Dict[str, Path]:
    """Ánh xạ ảnh người dùng tự tải vào scenes/ (hỗ trợ .png/.jpg/.jpeg/.webp, đặt tên bất kỳ) thành scene_<id>.png chuẩn 16:9."""
    from PIL import Image

    scenes_dir = Path(scenes_dir)
    scenes_dir.mkdir(parents=True, exist_ok=True)
    exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

    # Thu thập các ảnh người dùng đưa vào (bỏ qua thumb_bg.* và ảnh fallback mặc định)
    all_imgs = sorted(
        p for p in scenes_dir.iterdir()
        if p.is_file()
        and p.suffix.lower() in exts
        and not p.stem.lower().startswith("thumb_bg")
        and not p.name.startswith(".")
    )
    user_pool = [p for p in all_imgs if not is_default_fallback_image(p)]
    if not user_pool:
        raise FileNotFoundError(
            f"Bạn đã chọn chế độ dùng ảnh tự tải lên nhưng chưa thấy ảnh nào trong '{scenes_dir}'. "
            f"Hãy tải ảnh (.png/.jpg/.webp) vào thư mục scenes/ (có thể đặt scene_01.jpg, scene_02.jpg... hoặc tên bất kỳ)."
        )

    def _fit_save_png(src: Path, dst: Path) -> Path:
        if src.resolve() == dst.resolve() and src.suffix.lower() == ".png":
            return dst
        with Image.open(src) as im:
            im = im.convert("RGB")
            tw, th = target_size
            iw, ih = im.size
            target_ratio = tw / th
            cur_ratio = iw / ih
            if cur_ratio > target_ratio:
                new_w = int(ih * target_ratio)
                left = (iw - new_w) // 2
                im = im.crop((left, 0, left + new_w, ih))
            else:
                new_h = int(iw / target_ratio)
                top = (ih - new_h) // 2
                im = im.crop((0, top, iw, top + new_h))
            if im.size != (tw, th):
                im = im.resize((tw, th), Image.Resampling.LANCZOS)
            with staged_output(dst, kind="image") as staged_img:
                im.save(str(staged_img), quality=95)
        return dst

    result: Dict[str, Path] = {}
    for idx, sid in enumerate(scene_ids):
        dst = scenes_dir / f"scene_{sid}.png"
        named = find_custom_image_with_stem(scenes_dir, f"scene_{sid}")
        if named is not None and not is_default_fallback_image(named):
            src = named
        else:
            src = user_pool[idx % len(user_pool)]
        _fit_save_png(src, dst)
        result[sid] = dst
    print(f"[IMG] ✓ Đã nạp {len(result)} cảnh từ ảnh tự tải lên của bạn trong {scenes_dir.name}/ (0 GPU).")
    return result


def create_fallback_dark_bg(out_path: Path, accent_rgb: Tuple[int, int, int] = (28, 36, 48)) -> Path:
    """Tạo ảnh nền tối nghệ thuật bằng Pillow (0 VRAM) nếu người dùng chọn bỏ qua SDXL."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = _render_fallback_dark_bg_image(accent_rgb=accent_rgb)
    with staged_output(out_path, kind="image") as staged_img:
        img.save(str(staged_img))
    return out_path


def make_thumbnail(
    bg_image_path: Path,
    headline_text: str,
    out_path: Path,
    workspace_root: Path,
    sub_badge: str = "",
    accent_color: Tuple[int, int, int] = (255, 215, 64),
    text_position: str = "bottom",
) -> Tuple[Path, Path]:
    """Dựng Thumbnail 1280x720 chữ to rõ chuẩn YouTube + xuất thêm bản thu nhỏ 320px để test đọc 2 giây."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFont

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.open(bg_image_path).convert("RGB")

    # Cắt khung chuẩn 16:9 rồi resize 1280x720
    tw, th = 1280, 720
    iw, ih = img.size
    target_ratio = tw / th
    cur_ratio = iw / ih
    if cur_ratio > target_ratio:
        new_w = int(ih * target_ratio)
        left = (iw - new_w) // 2
        img = img.crop((left, 0, left + new_w, ih))
    else:
        new_h = int(iw / target_ratio)
        top = (ih - new_h) // 2
        img = img.crop((0, top, iw, top + new_h))
    img = img.resize((tw, th), Image.Resampling.LANCZOS)

    # Tăng tương phản nhẹ và phủ gradient tối phía đặt chữ để chữ nổi bật ngay cả trên màn điện thoại
    img = ImageEnhance.Contrast(img).enhance(1.12)
    overlay = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for y in range(th):
        if text_position == "bottom":
            alpha = int(max(0, (y - th * 0.35) / (th * 0.65)) * 215)
        else:
            alpha = int(max(0, (th * 0.65 - y) / (th * 0.65)) * 215)
        odraw.line([(0, y), (tw, y)], fill=(0, 0, 0, min(225, alpha)))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    draw = ImageDraw.Draw(img)
    font_path = find_font(workspace_root, bold=True)
    headline = headline_text.strip().upper()
    lines = textwrap.wrap(headline, width=16)[:2]

    font_size = 94 if len(lines) == 1 and len(headline) <= 14 else 78
    font = ImageFont.truetype(str(font_path), font_size) if font_path else ImageFont.load_default()
    badge_font = ImageFont.truetype(str(font_path), 34) if font_path else ImageFont.load_default()

    if sub_badge:
        bx, by = 52, 42
        bbox = draw.textbbox((0, 0), sub_badge.upper(), font=badge_font)
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.rounded_rectangle([bx - 16, by - 10, bx + bw + 20, by + bh + 14], radius=10, fill=(195, 24, 24))
        draw.text((bx, by), sub_badge.upper(), font=badge_font, fill=(255, 255, 255))

    line_heights = []
    line_widths = []
    for ln in lines:
        bb = draw.textbbox((0, 0), ln, font=font, stroke_width=6)
        line_widths.append(bb[2] - bb[0])
        line_heights.append(bb[3] - bb[1])

    total_h = sum(line_heights) + max(0, len(lines) - 1) * 18
    y = th - total_h - 58 if text_position == "bottom" else 68

    for idx, (ln, lw, lh) in enumerate(zip(lines, line_widths, line_heights)):
        x = (tw - lw) // 2
        fill_col = accent_color if idx == len(lines) - 1 else (255, 255, 255)
        # Bóng đổ sâu
        draw.text((x + 5, y + 6), ln, font=font, fill=(0, 0, 0))
        # Chữ chính viền đen dày
        draw.text((x, y), ln, font=font, fill=fill_col, stroke_width=7, stroke_fill=(0, 0, 0))
        y += lh + 18

    with staged_output(out_path, kind="image") as staged_img:
        img.save(str(staged_img), quality=95)

    preview_path = out_path.with_name(f"{out_path.stem}_preview_320px.png")
    with staged_output(preview_path, kind="image") as staged_prev:
        img.resize((320, 180), Image.Resampling.LANCZOS).save(str(staged_prev))
    print(f"[THUMB] ✓ Đã tạo Thumbnail 1280x720 + bản test nhỏ 320px -> {out_path.name}")
    return out_path, preview_path
