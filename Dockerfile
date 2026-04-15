# 医嘱计费时空矛盾检测器 - Dockerfile
FROM python:3.10-slim

# 设置工作目录
WORKDIR /app

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# 安装系统依赖（用于 pandas 等库）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制源代码
COPY src/ ./src/
COPY templates/ ./templates/
COPY static/ ./static/
COPY config.yaml ./

# 创建必要的目录
RUN mkdir -p data logs output

# 暴露端口
EXPOSE 5000

# 默认启动 Web 服务
CMD ["python", "-m", "src.web_app", "--host", "0.0.0.0", "--port", "5000"]