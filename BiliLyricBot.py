import time
import threading
import requests
import re
import json
import os
import configparser
from urllib.parse import unquote

class BiliDanmukuSongPlayer:

    def __init__(self, config_file='config.json'):
        """
        初始化点歌机，从JSON配置文件读取参数
        """
        self.config = self.load_config(config_file)
        self.room_id = self.config.get('bilibili', {}).get('room_id', '')
        self.live_url = f"https://live.bilibili.com/{self.room_id}"
        self.cookie = self.config.get('bilibili', {}).get('cookie', '')
        self.filter_keywords = self.config.get('lyrics', {}).get('filter_keywords', '')
        self.csrf_token = self.config.get('bilibili', {}).get('csrf_token', '')
        self.w_rid = self.config.get('bilibili', {}).get('w_rid', '')

        # 歌词相关状态
        self.is_playing = False
        self.lyric_thread = None

    def load_config(self, config_file):
        """
        加载JSON配置文件[3,4](@ref)
        """
        config = {}
            
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            print(f"成功加载配置文件: {config_file}")
        except Exception as e:
            print(f"加载配置文件失败: {e}")
            config = {}
            
        return config

    def get_music_lyrics(self, song_name, artist=None):
        """获取歌曲歌词（支持原文和翻译）"""
        def get_song_id(song_name, artist=None):
            """通过网易云音乐API搜索歌曲ID"""
            search_url = "https://music.163.com/api/search/get/web"
            query = f"{song_name} {artist}" if artist else song_name
            params = {
                's': query,
                'type': 1,
                'offset': 0,
                'limit': 10
            }
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }

            try:
                response = requests.get(search_url, params=params, headers=headers, timeout=10)
                data = response.json()
                if data.get('code') == 200 and data['result']['songCount'] > 0:
                    return data['result']['songs'][0]['id']
                return None
            except Exception as e:
                return None

        def get_lyrics_by_song_id(song_id):
            """根据歌曲ID获取歌词"""
            lrc_url = f"https://music.163.com/api/song/lyric?os=pc&id={song_id}&lv=-1&tv=-1"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            try:
                response = requests.get(lrc_url, headers=headers, timeout=10)
                data = response.json()
                original_lrc = data['lrc']['lyric'] if 'lrc' in data and data['lrc']['lyric'] else None
                translated_lrc = data['tlyric']['lyric'] if 'tlyric' in data and data['tlyric']['lyric'] else None
                return original_lrc, translated_lrc
            except:
                return None, None

        def parse_lrc(lrc_text):
            """解析LRC歌词格式"""
            if not lrc_text:
                return []
                
            lines = lrc_text.split('\n')
            lyric_list = []
            time_tag_pattern = re.compile(r'\[(\d+):(\d+\.\d+)\]')
            
            for line in lines:
                tags = time_tag_pattern.findall(line)
                if not tags:
                    continue
                    
                text = time_tag_pattern.sub('', line).strip()
                if not text:
                    continue
                    
                for tag in tags:
                    minutes = int(tag[0])
                    seconds = float(tag[1])
                    total_seconds = minutes * 60 + seconds
                    lyric_list.append((total_seconds, text))
            
            lyric_list.sort(key=lambda x: x[0])
            return lyric_list

        # 主逻辑
        song_id = get_song_id(song_name, artist)
        if not song_id:
            print(f"未找到歌曲: {song_name}")
            return []
        
        original_lrc, translated_lrc = get_lyrics_by_song_id(song_id)
        
        if not original_lrc:
            print("无法获取歌词")
            return []
        
        print("解析歌词")
        original_lyrics = parse_lrc(original_lrc)
        translated_lyrics = parse_lrc(translated_lrc) if translated_lrc else []
        
        print("合并歌词")
        merged_lyrics = []
        lyric_dict = {}
        

        for time_stamp, text in original_lyrics:
            lyric_dict[time_stamp] = {'original': text, 'translated': ''}
        

        for time_stamp, text in translated_lyrics:
            if time_stamp in lyric_dict:
                lyric_dict[time_stamp]['translated'] = text
        

        for time_stamp in sorted(lyric_dict.keys()):
            # 限制歌词长度
            max_length = 40
            original_text = lyric_dict[time_stamp]['original']
            translated_text = lyric_dict[time_stamp]['translated']
            
            if len(original_text) > max_length:
                original_text = original_text[:max_length] + '...'
            if len(translated_text) > max_length:
                translated_text = translated_text[:max_length] + '...'
                
            merged_lyrics.append({
                'time': time_stamp,
                'original': original_text,
                'translated': translated_text
            })

        return merged_lyrics

    def send_danmaku(self, message):

        """
        发送弹幕到直播间（自动过滤元数据信息）
        """
        
        # 检查消息是否包含需要过滤的关键词
        should_filter = any(keyword in message for keyword in self.filter_keywords)
        
        if should_filter:
            print(f"过滤元数据信息: {message}")
            return True  # 直接返回成功，但不实际发送
        
        # 同时过滤空消息或过短消息
        if not message or len(message.strip()) < 2:
            print("跳过空消息或过短消息")
            return True

        url = f"https://api.live.bilibili.com/msg/send?web_location=444.8&w_rid={self.w_rid}&wts=1768746633"
        
        params = {
            "bubble": 0,
            "msg": message,
            "color": 16772431,
            "fontsize": 25,
            "mode": 1,
            "jumpfrom": 86002,
            "room_type": 0,
            "reply_mid": 0,
            "reply_attr": 0,
            "statistics": {"appId":100,"platform":5},

            "rnd": int(time.time() * 1000000),
            "csrf": f"{self.csrf_token}",
            "csrf_token": f"{self.csrf_token}",
            "roomid": f"{self.room_id}"
        }

        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Cookie": self.cookie,
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        try:
            response = requests.post(url, data=params, headers=headers, timeout=10)
            result = response.json()

            return True
        except Exception as e:
            return False

    def send_lyrics_sequence(self, lyrics_data):
        """按时间顺序发送歌词"""
        if not lyrics_data:
            print("没有可发送的歌词数据")
            return
        
        print(f"开始发送歌词，共{len(lyrics_data)}句")
        
        start_time = time.time()
        last_timestamp = 0
        interval = 1
        
        for i, lyric in enumerate(lyrics_data):
            if not self.is_playing:
                break
                
            # 计算需要等待的时间
            if i == 0:
                wait_time = lyric['time']
            else:
                wait_time = lyric['time'] - last_timestamp
            
            if wait_time > 0:
                time.sleep(wait_time)
            
            # 发送歌词
            if lyric['original'] and self.is_playing:
                self.send_danmaku(f"【{lyric['original']}】")
            
            # 如果有翻译，稍后发送翻译
            if lyric['translated'] and self.is_playing:
                time.sleep(interval)  # 原文和翻译之间的间隔
                self.send_danmaku(f"【{lyric['translated']}】")
            
            last_timestamp = lyric['time']
        
        if self.is_playing:
            print("歌词发送完成!")
        else:
            print("歌词发送已中断")

    def start_lyric_broadcast(self, song_name, artist=None):
        """开始歌词广播"""
        print(f"开始为歌曲《{song_name}》获取歌词...")
        lyrics = self.get_music_lyrics(song_name, artist)
        print("获得歌词成功")
        
        if lyrics:
            self.is_playing = True
            # 在新线程中发送歌词，避免阻塞主线程
            self.lyric_thread = threading.Thread(
                target=self.send_lyrics_sequence, 
                args=(lyrics,)
            )
            self.lyric_thread.daemon = True
            self.lyric_thread.start()
            return True
        else:
            return False

    def stop_lyric_broadcast(self):
        """停止歌词广播"""
        self.is_playing = False
        if self.lyric_thread and self.lyric_thread.is_alive():
            self.lyric_thread.join(timeout=5)
        print("歌词广播已停止")

def main():
    """主函数"""
    print("=== B站弹幕点歌机 - Cookie登录版 ===")
    
    # 创建点歌机实例（从配置文件读取参数）
    player = BiliDanmukuSongPlayer('config.json')
    
    try:
        song_name = input("请输入要播放的歌曲名: ").strip()
        if not song_name:
            print("歌曲名不能为空")
            return
            
        artist = input("请输入歌手名(可选，按回车跳过): ").strip() or None
        
        print("准备开始歌词广播...")
        time.sleep(2)
        
        # 开始歌词广播
        if player.start_lyric_broadcast(song_name, artist):
            print("歌词广播已开始，按回车键停止...")
            
            # 等待用户输入停止
            input()
            player.stop_lyric_broadcast()
        else:
            print("无法开始歌词广播，请检查歌曲名是否正确")
        
    except KeyboardInterrupt:
        print("\n用户中断程序")
    except Exception as e:
        print(f"程序运行出错: {e}")
    finally:
        player.stop_lyric_broadcast()
        print("程序结束")

if __name__ == "__main__":
    main()