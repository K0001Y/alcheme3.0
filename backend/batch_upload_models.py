#!/usr/bin/env python3
"""
批量上传模型文件到魔搭平台
"""
import os
import sys
from pathlib import Path
from upload_to_modelscope import upload_file_to_modelscope, upload_to_oss


def find_model_files(directory: str, extensions: list = None):
    """查找目录下的模型文件"""
    if extensions is None:
        extensions = [".pt", ".pth", ".onnx", ".ckpt", ".safetensors"]
    
    directory = Path(directory)
    model_files = []
    
    for ext in extensions:
        model_files.extend(directory.rglob(f"*{ext}"))
    
    return sorted(model_files)


def batch_upload(
    directory: str,
    api_key: str = None,
    purpose: str = "inference",
    use_oss: bool = False,
    model_prefix: str = None
):
    """
    批量上传模型文件
    
    Args:
        directory: 模型文件所在目录
        api_key: API Key
        purpose: 文件用途
        use_oss: 是否使用 OSS 上传
        model_prefix: 模型名称前缀（使用 OSS 时）
    """
    if not api_key:
        api_key = os.environ.get("DASHSCOPE_API_KEY")
        if not api_key:
            print("❌ 请提供 API Key 或设置环境变量 DASHSCOPE_API_KEY")
            sys.exit(1)
    
    directory = Path(directory)
    if not directory.exists():
        print(f"❌ 目录不存在: {directory}")
        sys.exit(1)
    
    model_files = find_model_files(str(directory))
    
    if not model_files:
        print(f"⚠️  在 {directory} 中未找到模型文件")
        return
    
    print(f"📁 找到 {len(model_files)} 个模型文件:")
    for f in model_files:
        size_mb = f.stat().st_size / 1024 / 1024
        print(f"   - {f.name} ({size_mb:.2f} MB)")
    
    print(f"\n🚀 开始批量上传...\n")
    
    success_count = 0
    fail_count = 0
    
    for i, model_file in enumerate(model_files, 1):
        print(f"\n[{i}/{len(model_files)}] 处理: {model_file.name}")
        
        try:
            if use_oss:
                if not model_prefix:
                    model_name = model_file.stem
                else:
                    model_name = f"{model_prefix}/{model_file.stem}"
                
                result = upload_to_oss(
                    model=model_name,
                    file_path=str(model_file),
                    api_key=api_key
                )
            else:
                result = upload_file_to_modelscope(
                    file_path=str(model_file),
                    api_key=api_key,
                    purpose=purpose,
                    description=f"模型文件: {model_file.name}"
                )
            
            if result:
                success_count += 1
            else:
                fail_count += 1
                
        except Exception as e:
            print(f"❌ 上传失败: {e}")
            fail_count += 1
    
    print(f"\n{'='*50}")
    print(f"📊 上传完成统计:")
    print(f"   ✅ 成功: {success_count}")
    print(f"   ❌ 失败: {fail_count}")
    print(f"   📦 总计: {len(model_files)}")
    print(f"{'='*50}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="批量上传模型文件到魔搭平台"
    )
    
    parser.add_argument(
        "--directory", "-d",
        default="weights",
        help="模型文件目录（默认: weights）"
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
        "--oss",
        action="store_true",
        help="使用 OSS 上传"
    )
    
    parser.add_argument(
        "--model-prefix", "-m",
        help="模型名称前缀（使用 --oss 时）"
    )
    
    args = parser.parse_args()
    
    batch_upload(
        directory=args.directory,
        api_key=args.api_key,
        purpose=args.purpose,
        use_oss=args.oss,
        model_prefix=args.model_prefix
    )

