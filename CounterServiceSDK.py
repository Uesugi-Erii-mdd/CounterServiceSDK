# coding: utf-8

import ssl
import time
import hmac
import base64
import orjson
import hashlib
import asyncio
import requests
import websockets

class AllPlatformsCounter:

    def __init__(self, api_key: str, api_secret: str):
        self.uri: str = ""
        self.api_key: str = api_key
        self.api_secret: str = api_secret
        self.ws = None  # 存储ws连接
        self.connected: bool = False  # 存储连接状态
    
    def get_signed(self, params:dict) -> str:
        """
        拼接需要签名的参数进行签名
        """
        # 拼接参数为查询字符串形式
        param_string = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        return hmac.new(self.api_secret.encode("utf-8"), param_string.encode("utf-8"), hashlib.sha256).hexdigest()
    
    def get_certification(self):
        """
        获取柜台服务器的ssl证书
        """
        uri = "https://api.tzquant.top/api/v1/get_cert"
        params = {
            "timestamp": int(time.time() * 1000),
        }
        signature = self.get_signed(params)
        params["signature"] = signature
        headers = {
            "X-MBX-APIKEY": self.api_key, 
            "Content-Type": "application/json"  
        }
        response = requests.post(uri, headers=headers, data=orjson.dumps(params))
        return response.json()

    async def subscribe(self):
        """
        连接完毕之后发送订阅消息
        """
        symbols = ['BTCUSDT', 'ETHUSDT']
        for strategy_id in ['YOUR_ACCOUNT_ID']:
            for channel in ['pos']:
                payload = {
                    "id": [0], "platforms": ["binance_spot"], 'symbols': symbols,
                    "strategy_id": strategy_id
                }
                payload['time_interval'] = 15
                current_time = int(time.time() * 1000)
                request_data = {
                    'timestamp': str(current_time)
                }
                signature = self.get_signed(request_data)
                data = {
                    "time": int(current_time / 1000),
                    "time_ms": current_time,
                    "channel": channel,
                    "event": 'subscribe',
                    "api_key": self.api_key,
                    "signature": signature,
                    "payload": payload
                }
                await self.send_message(orjson.dumps(data))
    
    async def connect(self):
        """
        长连接任务当连接断开时继续重连
        """
        # 获取柜台服务器的证书和ip
        response = self.get_certification()
        if response.get('code') == 200:
            ip = response["data"]["filename"].split(".crt")[0]
            self.uri = f"wss://{ip}:80"
            cert_base64 = response['data']['content']
            cert_pem = base64.b64decode(cert_base64).decode("utf-8")  # cert_pem即为获取的证书
            # 创建SSL上下文并禁用证书验证
            ssl_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
            ssl_context.load_verify_locations(cadata=cert_pem)  # 从内存加载证书
        while True:
            try:
                async with websockets.connect(self.uri, ssl=ssl_context, ping_interval=None, ping_timeout=None) as self.ws:
                    print("WsServer Connected!")
                    self.connected = True
                    await self.subscribe()
                    self.receive_task = asyncio.create_task(self.receive_mesage())
                    self.ping_task = asyncio.create_task(self.keep_alive())
                    await asyncio.gather(self.receive_task, self.ping_task)
                    self.connected = False
                await asyncio.sleep(5)
            except Exception as e:
                print(f'error: {e}')
                await asyncio.sleep(5)
    
    async def keep_alive(self):
        """
        心跳检测任务
        """
        try:
            while True:
                pong_waiter = await self.ws.ping()
                try:
                    await asyncio.wait_for(pong_waiter, timeout=60)
                except asyncio.TimeoutError:
                    print("ping/pong timeout")
                    if self.connected:
                        await self.ws.close()
                await asyncio.sleep(10)
        except Exception as e:
            if self.connected:
                await self.ws.close()
            print(f'error: {e}')
    
    async def receive_mesage(self):
        """
        接收服务器消息
        """
        try:
            async for message in self.ws:
                await self.on_message(message)
        except Exception as e:
            if self.connected:
                await self.ws.close()
            print(f'error: {e}')
    
    async def send_message(self, message):
        try:
            await self.ws.send(message)
        except Exception as e:
            if self.connected:
                await self.ws.close()
            print(f'error: {e}')

    async def on_message(self, message):
        """
        处理接收到的消息
        """
        try:
            data = orjson.loads(message)
            print(data)
        except Exception as e:
            print(f'error: {e}')

if __name__ == '__main__':
    app = AllPlatformsCounter("YOUR_API_KEY", "YOUR_API_SECRET")
    asyncio.run(app.connect())