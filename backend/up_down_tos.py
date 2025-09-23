import os
import tos
from tos import TosClientV2
from tos.exceptions import TosClientError, TosServerError
from dotenv import load_dotenv

load_dotenv()
# --- 配置信息（从环境变量获取）---
# 建议通过环境变量设置，以避免将敏感信息硬编码到代码中。
AK = os.getenv('AccessKeyID')
SK = os.getenv('SecretAccessKey')
ENDPOINT = "tos-cn-shanghai.volces.com"  # !!! 请替换为你的实际 Endpoint，例如 "tos-cn-beijing.volces.com" !!!
REGION = "cn-shanghai"      # !!! 请替换为你的实际 Region，例如 "cn-beijing" !!!

def upload_file_to_tos(client: TosClientV2, bucket_name: str, object_key: str, local_file_path: str) -> bool:
    """
    将本地文件上传到 TOS 存储桶。

    Args:
        client: 已初始化的 TosClientV2 对象。
        bucket_name: 目标存储桶的名称。
        object_key: 对象在存储桶中的键（路径，例如 'my_folder/my_file.txt'）。
        local_file_path: 要上传的本地文件的完整路径。

    Returns:
        如果上传成功返回 True，否则返回 False。
    """
    if not os.path.exists(local_file_path):
        print(f"错误：本地文件 '{local_file_path}' 不存在，无法上传。")
        return False

    print(f"尝试上传本地文件 '{local_file_path}' 到 TOS 桶 '{bucket_name}'，对象键为 '{object_key}'...")
    try:
        with open(local_file_path, 'rb') as f:
            # client.put_object 可以直接接受文件句柄作为内容
            client.put_object(bucket_name, object_key, content=f)
        print(f"成功上传文件 '{local_file_path}' 到 '{bucket_name}/{object_key}'。")
        return True
    except TosClientError as e:
        print(f'上传失败，客户端错误：消息:{e.message}, 原因: {e.cause}')
    except TosServerError as e:
        print(f'上传失败，服务端错误：代码: {e.code}, 请求ID: {e.request_id}, 消息: {e.message}, HTTP状态码: {e.status_code}')
    except Exception as e:
        print(f'上传失败，未知错误: {e}')
    return False

def download_file_from_tos(client: TosClientV2, bucket_name: str, object_key: str, local_file_path: str) -> bool:
    """
    从 TOS 存储桶下载对象到本地文件。
    此函数使用 `client.get_object_to_file` 方法，该方法直接将对象内容写入到指定的本地文件，
    对于大文件下载效率更高，且不会将整个文件内容加载到内存中。

    Args:
        client: 已初始化的 TosClientV2 对象。
        bucket_name: 源存储桶的名称。
        object_key: 对象在存储桶中的键（路径）。
        local_file_path: 下载文件将保存到的本地路径。

    Returns:
        如果下载成功返回 True，否则返回 False。
    """
    print(f"尝试从 TOS 桶 '{bucket_name}' 下载对象 '{object_key}' 到本地文件 '{local_file_path}'...")
    try:
        # 使用 get_object_to_file 直接将对象下载到本地文件
        client.get_object_to_file(bucket_name, object_key, local_file_path)

        # 验证文件是否已创建且非空
        if not os.path.exists(local_file_path) or os.path.getsize(local_file_path) == 0:
            print(f"错误：下载的本地文件 '{local_file_path}' 为空或未成功创建。")
            return False

        downloaded_size = os.path.getsize(local_file_path)
        print(f"成功下载对象 '{bucket_name}/{object_key}' 到 '{local_file_path}'。")
        print(f"下载文件大小：{downloaded_size} 字节。")
        return True
    except TosClientError as e:
        print(f'下载失败，客户端错误：消息:{e.message}, 原因: {e.cause}')
    except TosServerError as e:
        print(f'下载失败，服务端错误：代码: {e.code}, 请求ID: {e.request_id}, 消息: {e.message}, HTTP状态码: {e.status_code}')
    except Exception as e:
        print(f'下载失败，未知错误: {e}')
    return False

# --- 示例用法 ---
if __name__ == "__main__":
    client = None
    try:
        client = TosClientV2(AK, SK, ENDPOINT, REGION)
        print("TOS 客户端已初始化。")

        # !!! 请替换为你的实际存储桶名称 !!!
        test_bucket_name = "pyw"

        # --- 文本文件上传和下载示例 ---
        text_object_key = "my_test_document.mp4"
        local_upload_text_file = "蛇姐_1.mp4"
        local_download_text_file = "local_download_test.mp4"

        # # 2. 上传文本文件
        if upload_file_to_tos(client, test_bucket_name, text_object_key, local_upload_text_file):
            print("文本文件上传示例成功完成。")
        else:
            print("文本文件上传示例失败。")


        # print("\n--- 开始文本文件下载示例 ---")
        # 4. 下载文本文件
        # if download_file_from_tos(client, test_bucket_name, text_object_key, local_download_text_file):
        #     print("文本文件下载示例成功完成。")


    except TosClientError as e:
        print(f'主程序块失败，客户端错误：消息:{e.message}, 原因: {e.cause}')
    except TosServerError as e:
        print(f'主程序块失败，服务端错误：代码: {e.code}, 请求ID: {e.request_id}, 消息: {e.message}, HTTP状态码: {e.status_code}')
    except Exception as e:
        print(f'主程序块失败，未知错误: {e}')