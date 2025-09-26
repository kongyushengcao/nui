import os
import uuid
import tempfile
import shutil
from pathlib import Path
from typing import Optional
from starlette.staticfiles import StaticFiles
from fastapi import FastAPI, HTTPException, status, BackgroundTasks,APIRouter
from pydantic import BaseModel, Field
from openai import AsyncOpenAI
import trimesh
import numpy as np
from dotenv import load_dotenv
load_dotenv()

# --- 配置 ---
OPENAI_API_KEY = os.getenv("GLM_API_KEY")

MODELS_DIR = Path("../front/public")
MODELS_DIR.mkdir(exist_ok=True)

router_text_to_3d = APIRouter(
    prefix="/api",  # 路由前缀（可选，所有接口路径会加上/api）
    tags=["图片转文字"],  # 文档中分组标签（便于区分）
)

class TextTo3DCodeRequest(BaseModel):
    text_description: str = Field(..., example="一个红色的球体，上面有一个蓝色的立方体")
    model_format: str = Field("glb", example="glb", description="生成的 3D 模型格式 (obj, stl, glb)")

class GenerationResponse(BaseModel):
    job_id: str
    status: str
    message: str
    model_url: Optional[str] = None
    model_filename:Optional[str] = None
    generated_code: Optional[str] = None

# --- LLM 交互函数 (修改为接受 previous_error 参数) ---
async def _get_llm_generated_code(description: str, previous_error: Optional[str] = None) -> str:
    """
    调用 LLM 生成用于创建 3D 模型的 Python 代码。
    如果提供了 previous_error，则将其作为上下文传递给 LLM，引导其修正。
    """
    system_prompt = f"""
    你是一个高级的 3D 模型代码生成器。你的任务是根据用户的文本描述，生成一段 Python 代码来创建 3D 模型，注意是使用trimesh库，也就是将用户的文本描述换为几何形状的拼凑，能更好的顺利进行。
    请使用 `trimesh` 库。当用户输入物体形状时(一匹马)，一定要有着完整的身体(头、身体、四肢、尾巴、耳朵等部分)。
    
    你需要定义一个名为 `create_model_mesh()` 的函数，该函数不接受任何参数，并返回一个 `trimesh.Trimesh` 对象。
    **重要提示：请将所有生成的 Python 代码严格地包含在 ` ```python ` 和 ` ``` ` 标记之间。不要使用任何其他包装标记，例如 `<|begin_of_box|>` 或 `<|end_of_box|>`。**
    你生成的代码 **不应该** 包含 `import` 语句。
    
    **重要规则:**
    - 对于布尔运算 (`trimesh.boolean.union`), **所有参与运算的模型都必须是“水密”的封闭体积 (watertight volumes)**。
      - `trimesh.creation.box()`, `trimesh.creation.icosphere()`, `trimesh.creation.cylinder()`, `trimesh.creation.cone()`, `trimesh.creation.torus()` 默认都是封闭体积。
      - 如果你手动创建 `trimesh.Trimesh(vertices=..., faces=...)`，请确保它形成一个封闭的形状，并且**必须立即调用 `.fix_normals()`**。避免创建开放的平面或非体积网格用于布尔运算。
    - **角度转换:** 将度转换为弧度，请使用 `np.deg2rad(degrees)`。**没有 `trimesh.transformations.deg2rad`。**
    
    **可用函数参考 (请务必使用这些精确名称和参数):**
    - **标准形状:** 
      - 球体: `trimesh.creation.icosphere(radius=...)` (请使用 `icosphere` 而不是 `sphere`)
      - 方块/立方体: `trimesh.creation.box(extents=[x, y, z])`
      - 圆柱体: `trimesh.creation.cylinder(radius=..., height=...)`
      - 圆锥体: `trimesh.creation.cone(radius=..., height=...)`
      - 圆环体: `trimesh.creation.torus(major_radius=..., minor_radius=...)` (注意参数名是 `major_radius` 和 `minor_radius`)
    - **自定义形状:** `trimesh.Trimesh(vertices=..., faces=...)`
    - **修复模型:** `mesh.fix_normals()`
    - **布尔运算:** `trimesh.boolean.union([mesh1, mesh2, ...])`
    - **变换:**
      - **平移:** `mesh.apply_translation([x, y, z])`
      - **旋转和复杂变换:** `mesh.apply_transform(matrix)`。
      - **创建旋转矩阵:** `trimesh.transformations.rotation_matrix(angle, vector, point)`。
        - `angle` 是以弧度为单位的角度 (使用 `np.deg2rad(degrees)` 转换)。
        - `vector` 是旋转轴, 例如 `[1, 0, 0]` (X轴)。
        - `point` 是旋转中心, 通常是 `[0, 0, 0]`。
    
    补充函数：
    trimesh 库常用函数补充
    1. 创建标准形状 (trimesh.creation)
    球体: trimesh.creation.icosphere(radius=1.0, subdivisions=2)
    subdivisions: 控制球体的平滑度，值越大面越多。
    方块/立方体: trimesh.creation.box(extents=[x, y, z], transform=None)
    extents: 一个三元素的列表或数组，表示每个轴的长度。
    transform: 可选的 4x4 变换矩阵。
    圆柱体: trimesh.creation.cylinder(radius=1.0, height=1.0, sections=32, transform=None)
    sections: 圆周上的分段数，影响圆柱体的平滑度。
    圆锥体: trimesh.creation.cone(radius=1.0, height=1.0, sections=32, transform=None)
    圆环体: trimesh.creation.torus(major_radius=1.0, minor_radius=0.25, sections=32, transform=None)
    major_radius: 环的中心到管道中心的距离。
    minor_radius: 管道自身的半径。
    胶囊体: trimesh.creation.capsule(radius=1.0, height=1.0, sections=32, transform=None)
    圆盘: trimesh.creation.disk(radius=1.0, sections=32, transform=None)
    环形 (Annulus): trimesh.creation.annulus(radius_outer=1.0, radius_inner=0.5, sections=32, transform=None)
    坐标轴: trimesh.creation.axes(origin=None, transform=None, axis_length=1.0, axis_radius=0.01)
    用于可视化坐标系。
    2. 创建自定义形状
    从顶点和面创建网格: trimesh.Trimesh(vertices=..., faces=..., process=True)
    vertices: (n, 3) 的 NumPy 数组，表示顶点坐标。
    faces: (m, 3) 的 NumPy 数组，表示面的顶点索引。
    process=True: 默认会进行一些自动处理，如计算法线、连接组件等。
    从点创建点云: trimesh.PointCloud(points=..., colors=None)
    points: (n, 3) 的 NumPy 数组，表示点坐标。
    colors: 可选的 (n, 3) 或 (n, 4) 的 NumPy 数组，表示点的颜色。
    从 2D 多边形挤出: trimesh.creation.extrude_polygon(polygon, height, transform=None)
    polygon: 一个 shapely.geometry.Polygon 对象或 trimesh.path.Path2D 对象。
    height: 挤出的高度。
    旋转 2D 路径: trimesh.creation.revolve(profile, angle=None, sections=32, transform=None)
    profile: 一个 trimesh.path.Path2D 对象，表示要旋转的 2D 轮廓。
    3. 布尔运算 (trimesh.boolean 模块)
    并集: trimesh.boolean.union([mesh1, mesh2, ...], engine='scad')
    差集: trimesh.boolean.difference(mesh1, mesh2, engine='scad')
    交集: trimesh.boolean.intersection([mesh1, mesh2, ...], engine='scad')
    异或: trimesh.boolean.xor([mesh1, mesh2, ...], engine='scad')
    engine: 可选参数，通常使用 'scad' (需要安装 OpenSCAD) 或 'blender' (需要安装 Blender)。trimesh 也可以在某些情况下使用 pyembree 或 libmesh 进行布尔运算，但通常需要外部依赖。
    4. 变换 (mesh 方法和 trimesh.transformations 模块)
    平移: mesh.apply_translation([x, y, z])
    直接修改网格的顶点位置。
    也可以使用 mesh.vertices += [x, y, z]。
    缩放: mesh.apply_scale(factor)
    factor: 缩放因子（可以是单个浮点数进行均匀缩放，或 [sx, sy, sz] 进行非均匀缩放）。
    旋转和复杂变换: mesh.apply_transform(matrix)
    matrix: 一个 4x4 的齐次变换矩阵。
    创建变换矩阵 (trimesh.transformations):
    平移矩阵: trimesh.transformations.translation_matrix([x, y, z])
    缩放矩阵: trimesh.transformations.scale_matrix(factor, origin=None)
    旋转矩阵: trimesh.transformations.rotation_matrix(angle, vector, point=None)
    angle: 弧度制角度 (使用 np.deg2rad(degrees) 转换)。
    vector: 旋转轴，例如 [1, 0, 0] (X轴)。
    point: 旋转中心，通常是 [0, 0, 0]。
    欧拉角旋转矩阵: trimesh.transformations.euler_matrix(ai, aj, ak, axes='sxyz')
    ai, aj, ak: 分别是绕 X, Y, Z 轴的旋转角度（弧度）。
    axes: 旋转顺序，如 'sxyz' (静态 X-Y-Z) 或 'rxyz' (动态 X-Y-Z)。
    四元数旋转矩阵: trimesh.transformations.quaternion_matrix(quaternion)
    quaternion: [w, x, y, z] 形式的四元数。
    组合矩阵: trimesh.transformations.compose_matrix(scale=None, shear=None, angles=None, translate=None, perspective=None)
    从缩放、剪切、欧拉角、平移、透视参数组合出 4x4 变换矩阵。
    将质心移到原点: mesh.center_mass 或 mesh.set_to_zero_origin()
    将边界框中心移到原点: mesh.center_bounding_box
    对齐向量: mesh.align_vectors(vector_start, vector_end)
    旋转网格，使其内部的一个向量 vector_start 与世界坐标系中的 vector_end 对齐。


    **示例 1: 简单组合**
    用户输入: "一个红色的球体，上面有一个蓝色的立方体"
    你的输出:
    ```python
    def create_model_mesh():
        sphere = trimesh.creation.icosphere(radius=1.0)
        sphere.visual.face_colors = [255, 0, 0, 255]
        box = trimesh.creation.box(extents=[0.8, 0.8, 0.8])
        box.apply_translation([0, 0, 1.2])
        box.visual.face_colors = [0, 0, 255, 255]
        return trimesh.boolean.union([sphere, box])
    ```

    **示例 2: 旋转操作**
    用户输入: "一根躺倒的绿色圆柱体"
    你的输出:
    ```python
    def create_model_mesh():
        # 1. 创建一个默认竖直的圆柱体
        cylinder = trimesh.creation.cylinder(radius=0.5, height=3.0)
        
        # 2. 创建一个旋转矩阵，使其围绕 Y 轴旋转 90 度
        angle_rad = np.deg2rad(90) # 注意这里使用 np.deg2rad
        rotation_axis = [0, 1, 0] # Y 轴
        rotation_matrix = trimesh.transformations.rotation_matrix(angle_rad, rotation_axis)
        
        # 3. 将旋转应用到圆柱体上
        cylinder.apply_transform(rotation_matrix)
        
        cylinder.visual.face_colors = [0, 255, 0, 255]
        return cylinder
    ```
    请根据以下用户描述生成代码：
    """

    user_message = description
    
    # 如果有之前的错误，将其添加到用户消息中，引导 LLM 修正
    if previous_error:
        user_message += (
            f"\n\n--- Previous attempt failed with error ---\n"
            f"Error: {previous_error}\n"
            f"Please generate corrected code based on the original description and this error."
        )

    try:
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
        
        print()

        cleaned_output = llm_output.strip()
        generated_code = ""
        
        if "```python" in cleaned_output:
            start_index = cleaned_output.find("```python") + len("```python")
            end_index = cleaned_output.rfind("```")
            if end_index > start_index:
                generated_code = cleaned_output[start_index:end_index].strip()
        
        # --- 如果没有找到 Markdown 代码块，则尝试从 <|begin_of_box|> ... <|end_of_box|> 中提取 ---
        # ⚠️ 确保你已经将这整个 if 块添加到你的代码中 ⚠️
        if not generated_code and "<|begin_of_box|>" in cleaned_output:
            start_index = cleaned_output.find("<|begin_of_box|>") + len("<|begin_of_box|>")
            end_index = cleaned_output.rfind("<|end_of_box|>")
            if end_index > start_index:
                generated_code = cleaned_output[start_index:end_index].strip()

        if generated_code:
            if "import numpy as np" in generated_code:
                generated_code = generated_code.replace("import numpy as np", "").strip()
            return generated_code
        else:
            raise ValueError(f"LLM 未能生成有效的 Python 代码块。原始输出:\n{llm_output}")

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"调用 LLM 失败: {e}"
        )

# --- 安全执行 LLM 生成代码的函数 (修改为抛出 ValueError) ---
def _execute_llm_code_safely(code: str) -> trimesh.Trimesh:
    """
    安全地执行 LLM 生成的代码，并返回 trimesh.Trimesh 对象。
    
    此函数包含安全风险，仅用于演示。
    在生产环境中，请使用沙盒环境。
    """
    restricted_globals = {
        'trimesh': trimesh,
        'np': np,
        '__builtins__': {
            'print': print,
            'len': len,
            'range': range,
            'int': int,
            'float': float,
            'str': str,
            'list': list,
            'dict': dict,
            'tuple': tuple,
            'set': set,
            'sum': sum,
            'min': min,
            'max': max,
            'abs': abs,
            'round': round,
        }
    }
    
    local_namespace = {}
    
    try:
        exec(code, restricted_globals, local_namespace)
        
        if 'create_model_mesh' not in local_namespace:
            raise ValueError("LLM 生成的代码中未找到 'create_model_mesh()' 函数。")
            
        mesh = local_namespace['create_model_mesh']()
        
        if not isinstance(mesh, trimesh.Trimesh):
            raise TypeError("create_model_mesh() 函数未返回 trimesh.Trimesh 对象。")
            
        return mesh
        
    except Exception as e:
        # 捕获所有执行时错误，并将其包装成 ValueError 抛出
        # 这样调用者可以捕获并提取错误信息
        raise ValueError(f"执行 LLM 生成的代码失败或代码有误: {e}") from e

# --- 清理文件函数 (后台任务) ---
def _cleanup_file(file_path: Path):
    if file_path.exists():
        os.remove(file_path)
        print(f"清理了临时文件: {file_path}")

# --- 后端接口 (增加重试逻辑) ---
@router_text_to_3d .post(
    "/generate_3d_model_from_text",
    response_model=GenerationResponse,
    summary="通过文本描述生成 3D 模型",
    description="接收文本描述，使用 LLM 生成 trimesh 代码，然后执行代码并导出 3D 模型文件。"
)
async def generate_3d_model_from_text(
    request: TextTo3DCodeRequest
):
    if not request.text_description.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文本描述不能为空。"
        )
    
    job_id = str(uuid.uuid4())
    
    max_retries = 3 # 最多尝试 3 次
    current_error_message: Optional[str] = None
    final_generated_code: Optional[str] = None
    final_mesh: Optional[trimesh.Trimesh] = None

    for attempt in range(max_retries):
        try:
            print(f"Job {job_id}: Attempt {attempt + 1}/{max_retries}")
            
            # 1. 调用 LLM 生成代码，如果之前有错误，则传入
            generated_code = await _get_llm_generated_code(request.text_description, current_error_message)
            final_generated_code = generated_code # 存储当前生成的代码，以便最终返回或调试

            # 2. 安全执行 LLM 生成的代码
            mesh = _execute_llm_code_safely(generated_code)
            final_mesh = mesh # 存储成功生成的 mesh
            print(f"Job {job_id}: Code execution successful on attempt {attempt + 1}")
            break # 成功，跳出重试循环

        except ValueError as e: # 捕获 _execute_llm_code_safely 抛出的 ValueError
            current_error_message = str(e) # 提取详细错误信息
            print(f"Job {job_id}: Code execution failed on attempt {attempt + 1} with error: {current_error_message}")
            if attempt == max_retries - 1:
                # 达到最大重试次数，仍然失败，抛出最终错误
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, # 400 表示用户输入或 LLM 生成的代码有问题
                    detail=f"在 {max_retries} 次尝试后仍未能成功生成和执行代码。最终错误: {current_error_message}"
                )
            # 否则，继续下一次循环，LLM 会收到 current_error_message 进行修正
        except HTTPException as e:
            # 这通常是 LLM API 调用失败的错误，直接重新抛出
            raise e
        except Exception as e:
            # 捕获其他任何意外错误
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"生成 3D 模型时发生未知错误: {e}"
            )
    
    if final_mesh is None:
        # 如果循环结束 final_mesh 仍然是 None，说明所有尝试都失败了
        # (理论上应该在循环中通过 HTTPException 抛出，这里作为额外保障)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="未能成功生成 3D 模型，请检查描述或重试。"
        )

    # 3. 保存生成的 3D 模型 (使用最终成功的 mesh)
    model_filename = f"{job_id}.{request.model_format.lower()}"
    model_path = MODELS_DIR / model_filename
    
    if request.model_format.lower() == "glb":
        try:
            final_mesh.export(str(model_path), file_type='glb')
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"导出 GLB 模型失败，可能缺少 pygltflib 库: {e}"
            )
    else:
        final_mesh.export(str(model_path), file_type=request.model_format.lower())

    
    model_url = f"/models/{model_filename}"
    return GenerationResponse(
        job_id=job_id,
        status="completed",
        message="3D 模型已成功生成。",
        model_url=model_url,
        model_filename = model_filename,
        generated_code=final_generated_code # 返回最终成功的代码
    )

