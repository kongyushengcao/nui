from fastapi import FastAPI, HTTPException, Query, APIRouter, File, Form, UploadFile
from fastapi.responses import JSONResponse
from openai import OpenAI
import base64
import os
from typing import Optional
import uuid
import shutil
import mimetypes
from dotenv import load_dotenv
from pydantic import BaseModel  # 用于定义请求体结构（可选，提升接口规范性）
from up_down_tos import TosClientV2, upload_file_to_tos, download_file_from_tos, AK, SK, ENDPOINT, REGION
# ---------------------- 初始化配置 ----------------------
# 加载.env环境变量（API密钥等）
load_dotenv()
# 创建FastAPI应用实例（可添加文档标题、版本等信息）
router_image_to_text = APIRouter(
    prefix="/api",  # 路由前缀（可选，所有接口路径会加上/api）
    tags=["图片转文字"],  # 文档中分组标签（便于区分）
)

# --- 配置信息 ---
# 定义本地目录，图片将从 TOS 下载到此处进行分析
LOCAL_PICTURE_DIR = os.path.join(os.path.dirname(__file__), "picture")
os.makedirs(LOCAL_PICTURE_DIR, exist_ok=True)
print(f"本地图片存储目录: {LOCAL_PICTURE_DIR}")

# 定义临时目录，用于存储前端上传的图片，然后上传到 TOS
TEMP_UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "temp_uploads")
os.makedirs(TEMP_UPLOAD_DIR, exist_ok=True)
print(f"临时上传目录: {TEMP_UPLOAD_DIR}")

# TOS 存储桶名称
TOS_BUCKET_NAME = "pyw" # !!! 请替换为你的实际 TOS 存储桶名称 !!!
if not TOS_BUCKET_NAME:
    print("警告: TOS_BUCKET_NAME 未设置，TOS 功能可能无法正常工作。")

# 初始化 TOS 客户端（确保在应用启动时只初始化一次）
tos_client = None
if AK and SK:
    try:
        tos_client = TosClientV2(AK, SK, ENDPOINT, REGION)
        print("TOS 客户端已成功初始化。")
    except Exception as e:
        print(f"TOS 客户端初始化失败: {e}")
else:
    print("TOS 客户端未初始化，因为 AccessKeyID 或 SecretAccessKey 缺失。")


# ---------------------- 核心工具函数（复用原有逻辑） ----------------------
def image_to_data_uri(picture_path: str) -> str:
    """本地图片转Data URI（复用原有逻辑，增加路径合法性校验）"""
    # 1. 检查路径是否为有效文件
    if not os.path.isfile(picture_path):
        raise FileNotFoundError(f"图片路径无效或不是文件：{picture_path}")
    # 2. 识别MIME类型
    mime_type, _ = mimetypes.guess_type(picture_path, strict=False)
    if not mime_type or not mime_type.startswith("image/"):
        raise ValueError(f"不支持的图片格式，识别到MIME类型：{mime_type}（仅支持JPG/PNG/GIF等）")
    # 3. 读取并编码为Base64
    with open(picture_path, "rb") as f:
        base64_str = base64.b64encode(f.read()).decode("utf-8")
    # 4. 拼接Data URI
    return f"data:{mime_type};base64,{base64_str}"

def init_glm_client() -> OpenAI:
    """初始化GLM-4.5V客户端（复用原有逻辑）"""
    api_key = os.getenv("GLM_API_KEY")
    base_url = os.getenv("GLM_BASE_URL", "https://api.ppinfra.com/openai")
    if not api_key:
        raise ValueError("环境变量中未找到GLM_API_KEY，请检查.env文件")
    return OpenAI(base_url=base_url, api_key=api_key)

def call_glm_multimodal(
    client: OpenAI,
    image_data: str,
    user_prompt: str,
    model: str = "zai-org/glm-4.5v",
    max_tokens: int = 1500
) -> str:
    """调用GLM模型获取图片分析结果（改为返回完整字符串，而非直接打印）"""
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": image_data}}
            ]
        }
    ]
    try:
        # 关闭流式（FastAPI接口更适合返回完整结果，若需流式可后续扩展）
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            stream=False,
            max_tokens=max_tokens
        )
        # 提取完整响应内容
        full_content = response.choices[0].message.content
        if not full_content:
            raise ValueError("模型返回空响应")
        return full_content
    except Exception as e:
        raise Exception(f"GLM模型调用失败：{str(e)}") from e

# ---------------------- 定义请求体结构（可选，提升接口规范性） ----------------------
class ImageAnalysisRequest(BaseModel):
    """图片分析接口的请求体结构"""
    picture_name: str = File(..., description="要上传的图片文件")
    user_prompt: str | None = Query(
        default="请详细描述这张图片的主要内容，包括人物、物体、颜色等细节，说明出每个部分对应的简单几何模型，便于后续3D模型生成。模型使用简单几何物体（trimesh库），描述无需过多，避免复杂内容。注意***不要出现这两个`<|begin_of_box|>`、`<|end_of_box|>`标志。",
        description="自定义分析指令（默认指令已适配trimesh 3D生成需求）"
    )
    max_tokens: int = Query(default=1500, ge=500, le=3000, description="模型最大生成tokens数（500-3000）")


# ---------------------- 核心图片分析逻辑 (封装，保持不变) ----------------------
async def _perform_image_analysis_core_logic(request: ImageAnalysisRequest) -> str:
    """
    这个函数包含您原有的、不变的图片分析核心逻辑。
    它期望接收一个 ImageAnalysisRequest 对象。
    """
    print(f"核心分析逻辑被调用，图片名称: {request.picture_name}")
    print(f"用户指令: {request.user_prompt}")
    print(f"最大 Tokens: {request.max_tokens}")

    # 1. 拼接图片路径
    picture_path = os.path.join(LOCAL_PICTURE_DIR, request.picture_name)

    # 2. 图片转Data URI
    image_data_uri = image_to_data_uri(picture_path)

    # 3. 初始化GLM客户端并调用模型
    glm_client = init_glm_client()
    analysis_result = call_glm_multimodal(
        client=glm_client,
        image_data=image_data_uri,
        user_prompt=request.user_prompt,
        max_tokens=request.max_tokens
    )

    # (可选但推荐) 在核心分析完成后清理本地下载的图片文件
    # 如果您的分析逻辑只需要文件在调用期间存在，那么在这里删除是合适的。
    try:
        os.remove(picture_path)
        print(f"清理了本地下载的图片文件: {picture_path}")
    except OSError as e:
        print(f"清理本地下载文件 {picture_path} 时出错: {e}")

    return analysis_result




# ---------------------- FastAPI 接口定义 ----------------------
@router_image_to_text.post(
    "/api/image-analysis",
    summary="图片分析接口（调用GLM-4.5V）",
    response_description="图片的文字描述（用于3D模型生成）"
)
async def image_analysis(file: UploadFile = File(..., description="要上传的图片文件"),
    user_prompt: Optional[str] = Form(
        default="""请详细描述这张图片的主要内容，包括人物、物体、颜色等细节，说明出每个部分对应的简单几何模型，便于后续3D模型生成。模型使用简单几何物体（trimesh库），描述无需过多，避免复杂内容，但必须是trimesh库中有的函数。
        注意***不要出现这两个`<|begin_of_box|>`、`<|end_of_box|>`标志。
        """,
        description="自定义分析指令（默认指令已适配trimesh 3D生成需求）"
    ),
    max_tokens: int = Form(default=1500, ge=500, le=3000, description="模型最大生成tokens数（500-3000）")):
    """
    调用GLM-4.5V多模态模型分析图片，返回适配trimesh库的3D生成描述：
    - 输入：图片文件名（需放在 backend/picture 文件夹下）、可选自定义指令
    - 输出：图片文字描述、请求参数、状态
    """
    try:
        # 1. 生成唯一文件名 (UUID)
        file_extension = os.path.splitext(file.filename)[1]
        unique_filename = f"{uuid.uuid4()}{file_extension}"
        
        # 2. 将前端上传的文件内容暂时保存到本地临时目录
        temp_local_upload_path = os.path.join(TEMP_UPLOAD_DIR, unique_filename)
        try:
            with open(temp_local_upload_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            print(f"Uploaded file saved temporarily to: {temp_local_upload_path}")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"保存上传的临时文件失败: {e}")

        # 3. 将临时文件上传到 TOS
        tos_object_key = f"uploaded_images/{unique_filename}" # 在 TOS 中使用子文件夹组织
        upload_success = upload_file_to_tos(tos_client, TOS_BUCKET_NAME, tos_object_key, temp_local_upload_path)
        
        # 立即清理本地临时上传文件，无论上传到 TOS 是否成功
        try:
            os.remove(temp_local_upload_path)
            print(f"清理了临时上传文件: {temp_local_upload_path}")
        except OSError as e:
            print(f"清理临时上传文件 {temp_local_upload_path} 时出错: {e}")

        if not upload_success:
            raise HTTPException(status_code=500, detail="图片上传到 TOS 失败。")

        # 4. 从 TOS 下载文件到 LOCAL_PICTURE_DIR
        # 此时，文件将以 `unique_filename` 的名字保存在 `LOCAL_PICTURE_DIR` 中
        local_download_path = os.path.join(LOCAL_PICTURE_DIR, unique_filename)
        download_success = download_file_from_tos(tos_client, TOS_BUCKET_NAME, tos_object_key, local_download_path)

        if not download_success:
            raise HTTPException(status_code=500, detail="从 TOS 下载图片到本地存储失败。")

        # 5. 构造 ImageAnalysisRequest 对象，以供“不变的后端核心逻辑”使用
        # 这里的 `picture_name` 就是我们从 TOS 下载到本地的文件的唯一名称
        request = ImageAnalysisRequest(
            picture_name=unique_filename, # 传递UUID文件名给核心逻辑
            user_prompt=user_prompt,
            max_tokens=max_tokens
        )

        # 1. 拼接图片路径（固定图片文件夹为 backend/picture，可根据你的项目结构修改）
        PICTURE_DIR = os.path.join(os.path.dirname(__file__), "picture")  # 绝对路径，避免相对路径混乱
        # 确保picture文件夹存在（不存在则创建）
        if not os.path.exists(PICTURE_DIR):
            os.makedirs(PICTURE_DIR)
        picture_path = os.path.join(PICTURE_DIR, request.picture_name)

        # 2. 图片转Data URI
        image_data_uri = image_to_data_uri(picture_path)

        # 3. 初始化GLM客户端并调用模型
        glm_client = init_glm_client()
        analysis_result = call_glm_multimodal(
            client=glm_client,
            image_data=image_data_uri,
            user_prompt=request.user_prompt,
            max_tokens=request.max_tokens
        )

        # 4. 返回成功响应（可携带额外信息，方便后续扩展）
        return JSONResponse(
            status_code=200,
            content={
                "status": "success",
                "request_params": {
                    "picture_name": request.picture_name,
                    "picture_path": picture_path,
                    "max_tokens": request.max_tokens
                },
                "image_analysis_result": analysis_result,  # 核心：图片分析结果（给3D生成用）
                "tip": "可将 image_analysis_result 传入3D生成接口，用于生成trimesh模型"
            }
        )

    # 5. 异常处理（FastAPI标准HTTP异常返回）
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=f"图片未找到：{str(e)}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"参数/格式错误：{str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"服务器内部错误：{str(e)}")

# ---------------------- 本地运行入口（可选，方便调试） ----------------------
if __name__ == "__main__":
    import uvicorn
    # 启动Uvicorn服务器
    uvicorn.run(
        app="Picture_3D:app",
        host="127.0.0.1",
        port=2334,
        reload=True  # 开发环境启用自动重载，生产环境关闭
    )