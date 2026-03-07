#!/usr/bin/env python3
"""
上传文件到魔搭（ModelScope）平台
支持上传模型文件、配置文件等
"""
import os
import sys
import argparse
from pathlib import Path
from typing import Optional

try:
    from dashscope import Files, OssUtils
    from dashscope.common.error import DashScopeException
except ImportError:
    print("错误: 请先安装 dashscope: pip install dashscope")
    sys.exit(1)


def upload_file_to_modelscope(
    file_path: str,
    api_key: Optional[str] = None,
    purpose: str = "inference",
    description: Optional[str] = None,
    workspace: Optional[str] = None
):
    """
    上传文件到魔搭平台（使用 Files API）
    
    Args:
        file_path: 要上传的文件路径
        api_key: 魔搭 API Key（如果未提供，从环境变量 DASHSCOPE_API_KEY 读取）
        purpose: 文件用途，可选值: "fine-tune" 或 "inference"
        description: 文件描述
        workspace: 工作空间 ID
    
    Returns:
        上传结果信息
    """
    if not api_key:
        api_key = os.environ.get("DASHSCOPE_API_KEY")
        if not api_key:
            raise ValueError("请提供 API Key 或设置环境变量 DASHSCOPE_API_KEY")
    
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")
    
    print(f"📤 开始上传文件: {file_path.name}")
    print(f"   文件大小: {file_path.stat().st_size / 1024 / 1024:.2f} MB")
    print(f"   用途: {purpose}")
    
    try:
        response = Files.upload(
            file_path=str(file_path),
            purpose=purpose,
            description=description or f"上传文件: {file_path.name}",
            api_key=api_key,
            workspace=workspace
        )
        
        if response.status_code == 200:
            file_id = response.output.get("id")
            file_name = response.output.get("filename")
            file_size = response.output.get("bytes")
            print(f"✅ 上传成功!")
            print(f"   文件 ID: {file_id}")
            print(f"   文件名: {file_name}")
            print(f"   文件大小: {file_size} bytes")
            return response
        else:
            print(f"❌ 上传失败: {response.message}")
            return None
            
    except DashScopeException as e:
        print(f"❌ 上传出错: {e}")
        return None
    except Exception as e:
        print(f"❌ 未知错误: {e}")
        return None


def upload_to_oss(
    model: str,
    file_path: str,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None
):
    """
    上传文件到魔搭 OSS（用于模型文件）
    
    Args:
        model: 模型名称/ID
        file_path: 要上传的文件路径
        api_key: 魔搭 API Key
        base_url: 自定义 base URL
    
    Returns:
        OSS URL
    """
    if not api_key:
        api_key = os.environ.get("DASHSCOPE_API_KEY")
        if not api_key:
            raise ValueError("请提供 API Key 或设置环境变量 DASHSCOPE_API_KEY")
    
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")
    
    print(f"📤 开始上传模型文件到 OSS")
    print(f"   模型: {model}")
    print(f"   文件: {file_path.name}")
    print(f"   文件大小: {file_path.stat().st_size / 1024 / 1024:.2f} MB")
    
    try:
        oss_url, upload_certificate = OssUtils.upload(
            model=model,
            file_path=str(file_path),
            api_key=api_key,
            base_address=base_url
        )
        
        if oss_url:
            print(f"✅ 上传成功!")
            print(f"   OSS URL: {oss_url}")
            return oss_url
        else:
            print(f"❌ 上传失败")
            return None
            
    except Exception as e:
        print(f"❌ 上传出错: {e}")
        return None


def main():
    parser = argparse.ArgumentParser(
        description="上传文件到魔搭（ModelScope）平台",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 上传模型文件（使用 Files API）
  python upload_to_modelscope.py --file weights/YOLO/modelA_yolo11s_96.pt --purpose inference

  # 上传模型文件到 OSS
  python upload_to_modelscope.py --file weights/YOLO/modelA_yolo11s_96.pt --oss --model my-model

  # 使用环境变量中的 API Key
  export DASHSCOPE_API_KEY=your_api_key
  python upload_to_modelscope.py --file model.pt

  # 指定工作空间
  python upload_to_modelscope.py --file model.pt --workspace your_workspace_id
        """
    )
    
    parser.add_argument(
        "--file", "-f",
        required=True,
        help="要上传的文件路径"
    )
    
    parser.add_argument(
        "--api-key", "-k",
        help="魔搭 API Key（也可通过环境变量 DASHSCOPE_API_KEY 设置）"
    )
    
    parser.add_argument(
        "--purpose", "-p",
        default="inference",
        choices=["fine-tune", "inference"],
        help="文件用途（默认: inference）"
    )
    
    parser.add_argument(
        "--description", "-d",
        help="文件描述"
    )
    
    parser.add_argument(
        "--workspace", "-w",
        help="工作空间 ID"
    )
    
    parser.add_argument(
        "--oss",
        action="store_true",
        help="使用 OSS 上传（用于模型文件）"
    )
    
    parser.add_argument(
        "--model", "-m",
        help="模型名称/ID（使用 --oss 时必需）"
    )
    
    parser.add_argument(
        "--base-url",
        help="自定义 base URL（使用 --oss 时）"
    )
    
    args = parser.parse_args()
    
    if args.oss:
        if not args.model:
            print("❌ 使用 --oss 时必须指定 --model")
            sys.exit(1)
        result = upload_to_oss(
            model=args.model,
            file_path=args.file,
            api_key=args.api_key,
            base_url=args.base_url
        )
    else:
        result = upload_file_to_modelscope(
            file_path=args.file,
            api_key=args.api_key,
            purpose=args.purpose,
            description=args.description,
            workspace=args.workspace
        )
    
    if result:
        print("\n✨ 上传完成!")
        sys.exit(0)
    else:
        print("\n❌ 上传失败!")
        sys.exit(1)


if __name__ == "__main__":
    main()

