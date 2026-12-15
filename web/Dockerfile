# 只发布同源代理配置，浏览器无需读取后端环境变量。
FROM nginx:stable-alpine

COPY index.html /usr/share/nginx/html/
COPY conf/proxy/config.json /usr/share/nginx/html/config.json
COPY static/ /usr/share/nginx/html/static/
