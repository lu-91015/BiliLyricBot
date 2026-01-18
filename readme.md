# 自动从网易云拉取歌词并发送到指定直播间

# 系统要求
Python 3.6+
Windows/macOS/Linux

# 配置参数说明
## B站配置 (bilibili)

{
    "bilibili": {
        "room_id": "你的直播间ID",
        "cookie": "你的B站Cookie字符串",
        "csrf_token": "你的CSRF Token",
        "w_rid": "请求参数"
    },
    "lyrics": {
        "filter_keywords": ["作词", "作曲", "编曲", "制作人", "词曲", "Lyricist", "Composer", "Arranger", "Producer"]
    }
}

# 歌词配置 (lyrics)
filter_keywords: 需要过滤的关键词列表

# 使用方法
python bili_lyric_player.py

# 如何获取 Cookie csrf_token 以及 w_rid？
1. 进入直播间，按下 F12 打开开发者工具。
2. 打开网络 ![alt text](image.png)
3. 发送一条弹幕
4. Cookie 在响应标头中，w_rid 在请求 URL 中，csrf_token 在负载的表单数据中。