"""Kéo chọn hai vùng cố định trên ảnh xem trước đã lật gương của NB01."""

from base64 import b64encode
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .colab_env import probe_duration
from .video_renderer import (
    FrameRegion,
    ManualRemakeRegions,
    capture_remake_overlay_preview,
    remake_frame_size,
)


_PICKER = r"""
({name, previews}) => new Promise((resolve) => {
    const picker = document.createElement('section');
    picker.style.cssText = 'padding:12px;display:grid;gap:8px;justify-items:start';
    const add = (tag, label = '') => {
        const element = document.createElement(tag);
        element.textContent = label;
        picker.append(element);
        return element;
    };
    add('strong', name + ' · Ảnh đã lật gương');
    add('span', 'Kéo vùng 1 quanh logo Bilibili, rồi kéo vùng 2 quanh phụ đề Trung.');
    const frames = add('div');
    const tools = add('div');
    const canvas = add('canvas');
    canvas.style.cssText = 'max-width:100%;height:auto;touch-action:none;cursor:crosshair';
    canvas.setAttribute('aria-label', 'Ảnh video để kéo chọn logo và phụ đề');
    const message = add('span');
    message.setAttribute('aria-live', 'polite');
    const actions = add('div');
    const context = canvas.getContext('2d');
    const colors = ['#3de8ff', '#ffe36b'];
    const selections = [null, null];
    let active = 0;
    let start = null;
    let draft = null;
    let image;
    let ready = false;

    const button = (parent, label, click) => {
        const element = document.createElement('button');
        element.type = 'button';
        element.textContent = label;
        element.style.margin = '0 6px 4px 0';
        element.addEventListener('click', click);
        parent.append(element);
        return element;
    };
    const draw = () => {
        if (!ready) return;
        context.drawImage(image, 0, 0, canvas.width, canvas.height);
        selections.forEach((saved, index) => {
            const box = index === active && draft ? draft : saved;
            if (!box) return;
            const [x1, y1, x2, y2] = box;
            const x = x1 * canvas.width;
            const y = y1 * canvas.height;
            context.lineWidth = 2;
            context.strokeStyle = colors[index];
            context.strokeRect(x, y, (x2 - x1) * canvas.width, (y2 - y1) * canvas.height);
            context.fillStyle = colors[index];
            const labelY = Math.max(0, y - 18);
            context.fillRect(x, labelY, 18, 18);
            context.fillStyle = '#121212';
            context.font = 'bold 14px sans-serif';
            context.fillText(String(index + 1), x + 5, labelY + 14);
        });
    };
    const show = (preview) => {
        ready = false;
        const next = new Image();
        image = next;
        next.onload = () => {
            if (image !== next) return;
            canvas.width = next.naturalWidth;
            canvas.height = next.naturalHeight;
            ready = true;
            message.textContent = '';
            draw();
        };
        next.onerror = () => { message.textContent = 'Không đọc được ảnh này. Chọn mốc khác.'; };
        next.src = preview.url;
    };
    previews.forEach((preview) => button(frames, preview.label, () => show(preview)));
    const regionButtons = ['1 · Logo', '2 · Phụ đề'].map((label, index) =>
        button(tools, label, () => setActive(index)));
    function setActive(index) {
        active = index;
        regionButtons.forEach((el, i) => el.setAttribute('aria-pressed', String(i === active)));
        regionButtons.forEach((el, i) => { el.style.borderColor = i === active ? colors[i] : ''; });
        draw();
    }
    const confirm = button(actions, 'Áp dụng cho video này', () => finish(selections));
    confirm.disabled = true;
    button(actions, 'Bỏ qua video', () => finish(null));
    function finish(result) {
        picker.remove();
        resolve(result);
    }
    const point = (event) => {
        const rect = canvas.getBoundingClientRect();
        const clamp = (value) => Math.max(0, Math.min(1, value));
        return [clamp((event.clientX - rect.left) / rect.width), clamp((event.clientY - rect.top) / rect.height)];
    };
    canvas.addEventListener('pointerdown', (event) => {
        if (!ready || start || event.button !== 0) return;
        canvas.setPointerCapture(event.pointerId);
        start = point(event);
    });
    const update = (event) => {
        const [x, y] = point(event);
        draft = [Math.min(x, start[0]), Math.min(y, start[1]), Math.max(x, start[0]), Math.max(y, start[1])];
    };
    canvas.addEventListener('pointermove', (event) => {
        if (!start) return;
        update(event);
        draw();
    });
    canvas.addEventListener('pointerup', (event) => {
        if (!start) return;
        update(event);
        const [x1, y1, x2, y2] = draft;
        if (x2 - x1 >= 0.01 && y2 - y1 >= 0.01) {
            selections[active] = draft;
            if (active === 0 && !selections[1]) setActive(1);
            message.textContent = '';
        } else {
            message.textContent = 'Vùng quá nhỏ. Kéo lại để bao hết phần cần che.';
        }
        draft = start = null;
        confirm.disabled = !selections.every(Boolean);
        draw();
    });
    canvas.addEventListener('pointercancel', () => {
        draft = start = null;
        draw();
    });
    document.body.append(picker);
    setActive(0);
    show(previews[0]);
})
"""


def pick_mirrored_regions(source: Path, aspect: str, first_subtitle: float) -> list:
    """Đợi người dùng xác nhận vùng trên một trong ba ảnh xem trước."""
    from google.colab import output

    duration = probe_duration(source, strict=True)
    last = max(0.0, duration - 0.15)
    stamps = dict.fromkeys(round(max(0.0, min(last, sec)), 2)
                           for sec in (first_subtitle, duration * 0.30, duration * 0.65))
    with TemporaryDirectory(prefix="nb01-region-preview-") as tmp:
        previews = []
        for index, seconds in enumerate(stamps):
            print(f"[XEM TRƯỚC] Đang lấy ảnh {index + 1}/{len(stamps)} ở {seconds:.1f} giây…", flush=True)
            jpg = Path(tmp) / f"{index}.jpg"
            capture_remake_overlay_preview(source, jpg, aspect, seconds)
            previews.append({
                "label": f"{seconds:0.1f} giây",
                "url": "data:image/jpeg;base64," + b64encode(jpg.read_bytes()).decode("ascii"),
            })
        payload = json.dumps({"name": source.name, "previews": previews})
        print("[CHỜ CHỌN VÙNG] Hãy khoanh vùng 1 và 2 rồi bấm «Áp dụng cho video này» dưới ô Bước 2.", flush=True)
        selected = output.eval_js(f"({_PICKER})({payload})")
    if selected is None:
        raise ValueError(f"Đã bỏ qua chọn vùng cho {source.name}.")
    print("[CHỌN VÙNG] Đã nhận vùng logo và phụ đề. Tiếp tục xuất video.", flush=True)
    return selected


def resolve_manual_regions(
    boxes: list,
    aspect: str,
    mirror_horizontal: bool,
    logo_png: Path,
) -> ManualRemakeRegions:
    frame_w, frame_h = remake_frame_size(aspect)

    def to_region(box: list) -> FrameRegion:
        left, top, right, bottom = (float(value) for value in box)
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError("Tọa độ vùng chọn nằm ngoài ảnh xem trước.")
        x1, x2 = (2 * round(value * frame_w / 2) for value in (left, right))
        y1, y2 = (2 * round(value * frame_h / 2) for value in (top, bottom))
        width, height = x2 - x1, y2 - y1
        if min(width, height) < 8:
            raise ValueError("Vùng chọn quá nhỏ. Kéo lại để bao hết logo hoặc phụ đề.")
        x = x1 if mirror_horizontal else frame_w - x2
        return (x, y1, width, height)

    logo, subtitles = (to_region(box) for box in boxes)
    return ManualRemakeRegions(logo, subtitles, logo_png)
