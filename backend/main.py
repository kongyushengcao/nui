# main.py（主应用）
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import os
from openai import AsyncOpenAI
# 导入两个独立的路由模块
from Picture_3D import router_image_to_text
from Text_3D import router_text_to_3d
from dotenv import load_dotenv

from up_down_tos import TosClientV2, upload_file_to_tos, download_file_from_tos, AK, SK, ENDPOINT, REGION
load_dotenv()
# 1. 初始化FastAPI主应用
app = FastAPI(
    title="AI 3D生成服务（模块化路由）",
    description="通过 app.include_router 挂载两个独立路由：图片转文字、文本转3D",
    version="1.0.0"
)

# 2. 挂载静态文件（可选：前端可访问图片和模型）
BASE_DIR = Path(os.path.dirname(__file__))
MODELS_DIR = Path("../front/public")
app.mount("/static", StaticFiles(directory=BASE_DIR), name="static")
app.mount("/models", StaticFiles(directory=MODELS_DIR), name="models")
# 3. 核心：通过 app.include_router 挂载两个路由
# 挂载路由1：图片转文字
app.include_router(
    router_image_to_text,
    # 可额外添加依赖（如身份验证，可选）
    # dependencies=[Depends(verify_token)]
)
# 挂载路由2：文本转3D
app.include_router(
    router_text_to_3d,
    # 同理可添加依赖
)

origins = [
    "http://localhost:5173",  # 你的前端应用的地址
    "http://127.0.0.1:5173",  # 如果前端也可能使用 127.0.0.1
    # 生产环境时，这里要写你的前端部署的实际域名，例如 "https://your-frontend-domain.com"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,          # 允许的源列表
    allow_credentials=True,         # 允许发送 cookie
    allow_methods=["*"],            # 允许所有 HTTP 方法 (GET, POST, PUT, DELETE, OPTIONS等)
    allow_headers=["*"],            # 允许所有 HTTP 请求头
)

LOCAL_PICTURE_DIR = os.path.join(os.path.dirname(__file__), "picture")
os.makedirs(LOCAL_PICTURE_DIR, exist_ok=True)
print(f"本地图片存储目录: {LOCAL_PICTURE_DIR}")

# 定义临时目录，用于存储前端上传的图片，然后上传到 TOS
# 建议使用系统临时目录，或者一个明确的临时目录，并在处理完成后清理。
TEMP_UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "temp_uploads")
os.makedirs(TEMP_UPLOAD_DIR, exist_ok=True)
print(f"临时上传目录: {TEMP_UPLOAD_DIR}")

# TOS 存储桶名称
TOS_BUCKET_NAME = "pyw" # !!! 请替换为你的实际 TOS 存储桶名称 !!!
if not TOS_BUCKET_NAME:
    print("警告: TOS_BUCKET_NAME 未设置，TOS 功能可能无法正常工作。")

# 初始化 TOS 客户端（确保在应用启动时只初始化一次）
tos_client = None
if AK and SK: # 只有当 AK 和 SK 都存在时才尝试初始化客户端
    try:
        tos_client = TosClientV2(AK, SK, ENDPOINT, REGION)
        print("TOS 客户端已成功初始化。")
    except Exception as e:
        print(f"TOS 客户端初始化失败: {e}")
else:
    print("TOS 客户端未初始化，因为 AccessKeyID 或 SecretAccessKey 缺失。")



## 配置--------
OPENAI_API_KEY = os.getenv("GLM_API_KEY")
async def GLM_TEXT(text:str):
    """通过LLM（GLM）来实现对用户输入文本更恰当化处理，使其更好地配合3D模型，因为此时只有简单的几何模型"""
    system_prompt = f"""
    你是一个高级的 3D 模型代码生成器。你的任务是根据用户的文本描述，生成一段 Python 代码来创建 3D 模型，注意是使用trimesh库，也就是将用户的文本描述换为几何形状的拼凑，能更好的顺利进行。
    是使用 `trimesh` 库。当用户输入物体形状时(一匹马)，一定要有着完整的身体(头、身体、四肢、尾巴等部分)。

    你生成的文字部分 **不应该** 包含 `import` 语句。
    
    **重要规则:**
    - 对于布尔运算，所有模型都必须是“水密”的体积。
    
    **示例**
    用户输入: "生成一张人的半身照"
    你的输出:
    ``` 人物：头部（球体）、面部皮肤（平面+曲面）、眼睛（球体+平面）、鼻子（锥体）、嘴唇（曲面）、头发（长方体+曲线）；帽子（半球体）；绿色上衣（立方体）、蓝色内衬（立方体）、绿色纽扣（圆柱体）。背景：模糊绿色（平面）。
    ```
    
    请根据以下用户描述生成合适的文字：
    """

    user_message = text
    
    # 如果有之前的错误，将其添加到用户消息中，引导 LLM 修正
    client = AsyncOpenAI(
        base_url="https://api.ppinfra.com/openai",
        api_key=OPENAI_API_KEY,
    )

    model = "zai-org/glm-4.5v"
    stream = True
    max_tokens = 5000

    chat_completion_res = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ],
        stream=stream,
        max_tokens=max_tokens,
    )

    llm_output = ""
    if stream:
        async for chunk in chat_completion_res:
            if chunk.choices:
                content = chunk.choices[0].delta.content
                if content:
                    llm_output += content
                    print(content, end="", flush=True)
    else:
        llm_output = chat_completion_res.choices[0].message.content
        print(llm_output)
    return llm_output

# 4. 启动入口
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app="main:app",  # 主应用入口：文件名:app实例
        host="127.0.0.1",
        port=2333,
        reload=True  # 开发环境启用自动重载
    )