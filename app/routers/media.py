import base64
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from openai import OpenAI

from app.config import IMAGE_API_KEY, IMAGE_BASE_URL, IMAGE_MODEL
from app.schemas import ImageUploadResponse
from app.utils.auth import get_current_user

router = APIRouter(prefix="/media", tags=["媒体"])

IMAGE_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "chat-images"
IMAGE_DIR.mkdir(parents=True, exist_ok=True)

IMAGE_EXTENSIONS = {
    "jpeg": ".jpg",
    "jpg": ".jpg",
    "png": ".png",
    "webp": ".webp",
    "gif": ".gif",
    "bmp": ".bmp",
    "heic": ".heic",
    "heif": ".heif",
    "avif": ".avif",
    "svg+xml": ".svg",
}
MAX_IMAGE_SIZE = 8 * 1024 * 1024


@router.post("/images", response_model=ImageUploadResponse, status_code=201)
async def upload_chat_image(
    file: UploadFile = File(...),
    user_id: int = Depends(get_current_user),
):
    content_type = file.content_type or ""
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="仅支持 image/* 类型的图片")
    content = await file.read()
    if len(content) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=413, detail="图片过大，最大支持 8MB")

    subtype = content_type.split("/", 1)[1].lower()
    ext = IMAGE_EXTENSIONS.get(subtype, ".img")
    filename = f"chat_{user_id}_{uuid.uuid4().hex}{ext}"
    path = IMAGE_DIR / filename
    with open(path, "wb") as f:
        f.write(content)
    return ImageUploadResponse(url=f"/static/chat-images/{filename}")


@router.post("/images/generate", response_model=ImageUploadResponse)
def generate_chat_image(
    prompt: str = Form(...),
    user_id: int = Depends(get_current_user),
):
    if not IMAGE_API_KEY or not IMAGE_MODEL:
        raise HTTPException(status_code=400, detail="当前未配置图像生成模型")
    clean_prompt = prompt.strip()
    if not clean_prompt:
        raise HTTPException(status_code=400, detail="图片描述不能为空")

    client = OpenAI(api_key=IMAGE_API_KEY, base_url=IMAGE_BASE_URL)
    try:
        response = client.images.generate(
            model=IMAGE_MODEL,
            prompt=clean_prompt,
            size="1024x1024",
            n=1,
            response_format="b64_json",
        )
    except Exception:
        raise HTTPException(status_code=502, detail="图片生成失败，请稍后再试")

    b64 = response.data[0].b64_json if response.data else None
    if not b64:
        raise HTTPException(status_code=502, detail="图片生成失败，请稍后再试")

    filename = f"generated_{user_id}_{uuid.uuid4().hex}.png"
    path = IMAGE_DIR / filename
    with open(path, "wb") as f:
        f.write(base64.b64decode(b64))
    return ImageUploadResponse(url=f"/static/chat-images/{filename}")
