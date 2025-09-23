# main.py（主应用）
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import os
# 导入两个独立的路由模块
from Picture_3D import router_image_to_text
from Text_3D import router_text_to_3d

# 1. 初始化FastAPI主应用
app = FastAPI(
    title="AI 3D生成服务（模块化路由）",
    description="通过 app.include_router 挂载两个独立路由：图片转文字、文本转3D",
    version="1.0.0"
)

# 2. 挂载静态文件（可选：前端可访问图片和模型）
BASE_DIR = Path(os.path.dirname(__file__))
app.mount("/static", StaticFiles(directory=BASE_DIR), name="static")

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

# 4. 启动入口
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app="main:app",  # 主应用入口：文件名:app实例
        host="127.0.0.1",
        port=2333,
        reload=True  # 开发环境启用自动重载
    )