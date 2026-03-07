FROM modelscope-registry.cn-beijing.cr.aliyuncs.com/modelscope-repo/python:3.10

# 设置环境变量
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# 设置工作目录
WORKDIR /app

# 先复制 requirements.txt 以利用 Docker 缓存层
COPY backend/requirements.txt /app/requirements.txt

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 复制所有后端代码到 /app
# 注意：这会复制 backend/ 目录下的所有内容（除了 .dockerignore 中排除的）
COPY backend/ /app/

# 创建必要的目录
RUN mkdir -p /app/temp /app/memory

# 详细验证文件是否复制成功
RUN echo "=========================================" && \
    echo "=== 文件列表检查 ===" && \
    echo "=========================================" && \
    echo "当前目录内容:" && \
    ls -la /app/ && \
    echo "" && \
    echo "Python 文件:" && \
    find /app -maxdepth 1 -name "*.py" -type f | head -10 && \
    echo "" && \
    echo "routers 目录:" && \
    ls -la /app/routers/ 2>/dev/null || echo "routers 目录不存在" && \
    echo "" && \
    echo "services 目录:" && \
    ls -la /app/services/ 2>/dev/null || echo "services 目录不存在" && \
    echo "" && \
    echo "models 目录:" && \
    ls -la /app/models/ 2>/dev/null || echo "models 目录不存在" && \
    echo "" && \
    echo "utils 目录:" && \
    ls -la /app/utils/ 2>/dev/null || echo "utils 目录不存在" && \
    echo "=========================================" && \
    echo "检查 main.py 是否存在:" && \
    test -f /app/main.py && echo "✓ main.py 存在" || echo "✗ main.py 不存在" && \
    echo "检查 config.py 是否存在:" && \
    test -f /app/config.py && echo "✓ config.py 存在" || echo "✗ config.py 不存在"

# 暴露端口（使用环境变量 PORT，默认 7860）
EXPOSE 7860

# 启动应用
CMD ["python", "-u", "main.py"]
