#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
上传 alcheme 项目的模型文件到魔搭平台
"""
import os
import sys
from pathlib import Path

# 设置 Windows 控制台编码为 UTF-8
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        # Python < 3.7
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

try:
    from dashscope import Files
    from dashscope.common.error import DashScopeException
except ImportError:
    print("❌ 错误: 请先安装 dashscope")
    print("安装命令: pip install dashscope 或 uv add dashscope")
    sys.exit(1)

def upload_file_to_modelscope(
    file_path: str,
    api_key: str,
    purpose: str = "inference",
    description: str = None,
    workspace: str = None
):
    """上传文件到魔搭平台"""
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


def get_model_files():
    """获取项目中需要上传的模型文件列表"""
    base_dir = Path(__file__).parent.parent
    weights_dir = base_dir / "backend" / "weights"
    
    model_files = []
    
    # YOLO 模型文件
    yolo_dir = weights_dir / "YOLO"
    if yolo_dir.exists():
        for pt_file in yolo_dir.glob("*.pt"):
            model_files.append({
                "path": pt_file,
                "description": f"YOLO 模型: {pt_file.name}"
            })
    
    # Yolo-FaceEmotionAI 模型文件
    face_emotion_dir = weights_dir / "Yolo-FaceEmotionAI" / "models"
    if face_emotion_dir.exists():
        for pt_file in face_emotion_dir.glob("*.pt"):
            model_files.append({
                "path": pt_file,
                "description": f"面部情绪识别模型: {pt_file.name}"
            })
    
    return model_files


def main():
    """主函数：批量上传模型文件"""
    # 检查 API Key - 优先从环境变量，其次从配置文件
    api_key = os.environ.get("DASHSCOPE_API_KEY")
    
    # 如果环境变量没有，尝试从配置文件读取
    if not api_key:
        try:
            # 切换到 backend 目录以确保能找到 config.yml
            script_dir = Path(__file__).parent
            os.chdir(script_dir)
            
            from config import ConfigLoader
            config_loader = ConfigLoader()
            config = config_loader.load_config()
            # 尝试从 speech_to_text 配置读取（DashScope API Key）
            if hasattr(config, 'speech_to_text') and config.speech_to_text:
                api_key = config.speech_to_text.api_key
                if api_key:
                    print("✓ 从配置文件读取 API Key")
        except Exception as e:
            # 配置文件读取失败，忽略
            pass
    
    if not api_key:
        print("❌ 错误: 请先设置环境变量 DASHSCOPE_API_KEY 或在 config.yml 中配置")
        print("\n设置方法:")
        print("  方法1 - 环境变量 (Windows PowerShell):")
        print('    $env:DASHSCOPE_API_KEY="your_api_key"')
        print("  方法2 - 环境变量 (Windows CMD):")
        print('    set DASHSCOPE_API_KEY=your_api_key')
        print("  方法3 - 配置文件:")
        print("    在 backend/config.yml 的 speech_to_text.api_key 中设置")
        sys.exit(1)
    
    # 获取模型文件列表
    model_files = get_model_files()
    
    if not model_files:
        print("⚠️  未找到模型文件")
        sys.exit(0)
    
    print(f"📦 找到 {len(model_files)} 个模型文件:\n")
    for i, item in enumerate(model_files, 1):
        size_mb = item["path"].stat().st_size / 1024 / 1024
        print(f"  {i}. {item['path'].name} ({size_mb:.2f} MB)")
        print(f"     路径: {item['path']}")
    
    print(f"\n🚀 开始上传到魔搭平台...\n")
    print("=" * 60)
    
    success_count = 0
    fail_count = 0
    results = []
    
    for i, item in enumerate(model_files, 1):
        model_file = item["path"]
        description = item["description"]
        
        print(f"\n[{i}/{len(model_files)}] 上传: {model_file.name}")
        print(f"描述: {description}")
        
        try:
            result = upload_file_to_modelscope(
                file_path=str(model_file),
                api_key=api_key,
                purpose="inference",
                description=description
            )
            
            if result:
                success_count += 1
                file_id = result.output.get("id", "N/A")
                results.append({
                    "file": model_file.name,
                    "id": file_id,
                    "status": "success"
                })
            else:
                fail_count += 1
                results.append({
                    "file": model_file.name,
                    "status": "failed"
                })
                
        except Exception as e:
            print(f"❌ 上传失败: {e}")
            fail_count += 1
            results.append({
                "file": model_file.name,
                "status": "error",
                "error": str(e)
            })
    
    # 打印总结
    print("\n" + "=" * 60)
    print("📊 上传完成统计:")
    print(f"   ✅ 成功: {success_count}")
    print(f"   ❌ 失败: {fail_count}")
    print(f"   📦 总计: {len(model_files)}")
    print("=" * 60)
    
    # 打印成功上传的文件 ID
    if success_count > 0:
        print("\n✅ 成功上传的文件 ID:")
        for r in results:
            if r.get("status") == "success":
                print(f"   {r['file']}: {r['id']}")
    
    # 打印失败的文件
    if fail_count > 0:
        print("\n❌ 上传失败的文件:")
        for r in results:
            if r.get("status") != "success":
                error_msg = r.get("error", "未知错误")
                print(f"   {r['file']}: {error_msg}")
    
    print()
    
    if fail_count == 0:
        print("✨ 所有文件上传成功!")
        sys.exit(0)
    else:
        print("⚠️  部分文件上传失败，请检查错误信息")
        sys.exit(1)


if __name__ == "__main__":
    main()

