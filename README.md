# 柜台使用文档

## 使用前账户准备

1. 从网站上的子账户管理功能内进行添加新账户，按照网站提示填写对应的信息，然后使用网站IP地址列表内的IP地址去交易所申请只读的api_key和api_secret
2. 添加完信息之后点击启动柜台，然后等待三到五分钟开始交易即可

## 柜台提供的服务

### api_key和api_secret获取方式

1. 在添加完子账户之后，进入网站的接口管理页面进行申请虚拟子账户的api_key和api_secret
2. 选择虚拟子账户id，并填写需要访问服务的机器IP地址列表，并且选择刚刚启动的子账户的编号
3. 保存网站提供给的api_key和api_secret，**注意api_secret只会显示一次需妥善保存**

### 服务签名方式介绍

柜台提供的所有服务都需使用网站对应的api_key和api_secret进行签名，签名example如下

```python
# coding: utf-8
import time
import hmac
import hashlib


def get_signed(params):
    # 拼接参数为查询字符串形式
    param_string = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret = "your_secret"
    return hmac.new(
        secret.encode("utf-8"),
        param_string.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


current_time = int(time.time() * 1000)
request_data = {
    'timestamp': str(current_time)
}
signature = get_signed(request_data)  # signature即为使用api_secret进行签名的字符串
```

### 服务证书获取方式

柜台提供的服务都需要使用tls加密，由于证书问题目前需要向中心服务器请求证书进行加密，使用方式如下

```python
# coding: utf-8
import base64
import requests
import hmac
import time
import hashlib

url = "https://api.tzquant.top/api/v1/get_cert"

def generate_signature(params: dict, secret_key: str) -> str:
   """
   :param params:  request params dict
   :param secret_key:  secret key
   :return:  signature
   """
   filtered_params = {k: v for k, v in params.items() if v is not None}
   query_string = '&'.join([f"{key}={value}" for key, value in sorted(filtered_params.items())])
   signature = hmac.new(secret_key.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
   return signature

api_key = "..."     # 虚拟子账户的key
secret_key = "..."  # 虚拟子账户的secret

params = {
   "timestamp": int(time.time() * 1000),
}

signature = generate_signature(params, secret_key)
params["signature"] = signature

headers = {
   "X-MBX-APIKEY": api_key,
   "Content-Type": "application/json"
}

response = requests.post(
   url,
   headers=headers,
   json=params,
   timeout=5
)

if response.status_code == 200:
   result = response.json()
   cert_base64 = result['data']['content']
   cert_pem = base64.b64decode(cert_base64).decode("utf-8")  # cert_pem即为获取的证书
```

### ws推送服务

#### ws连接推送的客户端id

当成功连接到ws服务端的时候，服务端会马上发送一条welcome消息并携带cliend_id，客户端最好存储这个id以便后续出现问题进行日志回溯

welcome消息的格式为

```text
{
  "ts": 1765179609410,  # 消息出网时间
  "c": "welcome",  # 消息频道为welcome
  "r": {
    "ci": "Jokje1mWQo2iGdY5ch7NQA"  # 服务端发送的客户端id
  }
}
```

#### ws错误介绍

1. 若超出请求的限制则会收到以下错误，限制为1分钟消息请求600次，如果收到此错误请暂停访问等待限制解除
   ```json
   {"r": "fail", "e": "The number of requests for your_ip exceeds the limit", "ts": 1749713866457}
   ```
2. 若柜台服务未连接到ws服务则会收到以下错误，如果收到此错误请等待柜台连接到ws服务，大概为3-10分钟
   ```json
   {"c": "订阅的频道", "e": "subscribe", "r": {"s": "fail", "e": "The CounterServer corresponding to this strategy_id is not connected to the server. Please try again later!"}, "ts": 1749713866457}
   ```
3. 若相同的ws连接多次请求内发送的虚拟子账户id不同则会收到以下错误，每个ws连接请使用相同的虚拟子账户id订阅参数，并且签名使用的api_key和api_secert也需相同
   ```json
   {"c": "订阅的频道", "e": "subscribe", "r": {"s": "fail", "e": "This subscribe strategy_id or id is not equal to first time."}, "ts": 1749713866457}
   ```
4. 若time_interval参数发送了但是小于5则会收到以下错误，time_interval参数最小为5
   ```json
   {"c": "订阅的频道", "e": "subscribe", "r": {"s": "fail", "e": "If the time_interval parameter is used, time_interval must rather than or eaual 5!"}, "ts": 1749713866457}
   ```

#### ws订阅参数介绍

##### 通用参数枚举定义

订阅频道（channel）

* pos：交易对持仓频道
* usertrades：交易对成交记录频道
* orders: 交易对挂单列表频道
* earn：余币宝频道
* balances：币种余额频道
* assets：交易所余额频道

事件类型（event）

* subscribe：订阅频道
* unsubscribe：退订频道
* update：频道增量更新
* scheduled_update：频道定时更新

子账户编号（id）

* id由-1开始范围为[-1, 20]，-1为主账户id包含此策略编号下所有的虚拟子账户，其他的编号则为虚拟子账户id

平台（platforms）

1. 以下参数可以channel为assets
    * gate: Gate交易所
    * binance: 币安交易所

2. 以下参数可以channel为除assets之外的channel
    * binance_spot：币安现货
    * binance_swap_u： 币安USDT永续合约
    * binance_swap_c：币安币本位永续
    * gate_spot：Gate现货
    * gate_swap_u：Gate期货

交易对（symbols）

* symbols为对应platform内所有能交易的交易对

币种（currencys）

* currencys为platform内存在的余额币种

子账户编号（strategy_id）

* strategy_id为网站填写完账户信息之后生成的编号

更新事件间隔（time_interval）

* time_interval必须为正整数，单位为s

##### 各频道订阅参数介绍

###### 持仓频道

1. 主要参数介绍

| 参数名       | 参数类型   | 参数解释                                                       |
|:----------|:-------|:-----------------------------------------------------------|
| time_ms   | number | 消息的创建时间戳，单位为ms，需和签名使用的时间戳一致                                |
| channel   | string | 需要订阅的频道                                                    |
| event     | string | 订阅事件如果需订阅为subscribe，退订则为unsubscribe（update为服务器推送的事件订阅时不使用） |
| api_key   | string | 网站申请的虚拟子账户的key，需和payload参数内的虚拟子账户编号对应                      |
| signature | string | 使用time_ms参数进行签名过后的字符串用于服务器鉴权                               |
| payload   | string | 订阅的详细信息                                                    |

2. payload内详细参数介绍

| 参数名           | 参数类型         | 参数解释                                             |
|:--------------|:-------------|:-------------------------------------------------|
| id            | list[number] | 虚拟子账户id（只需填一个虚拟子账户id）                            |
| platforms     | list[string] | 需要订阅的平台，枚举详情见通用参数枚举定义                            |
| symbols       | list[string] | 需要订阅的交易对，枚举详情见通用参数枚举定义，可使用all订阅platforms对应的所有交易对 |
| strategy_id   | string       | api_key对应的子账户编号                                  |
| time_interval | number       | 持仓更新间隔时间单位为s，即订阅的交易对不交易也会在此间隔内进行推送一次             |

3. 订阅消息和更新消息解释
   ```text
   订阅持仓消息格式
   {
      "time_ms": 1736409306376,  # 消息创建时间
      "channel": "pos",  # 订阅频道
      "event": "subscribe",  # 订阅事件
      "api_key": "...",  # 0号虚拟子账户对应的api_key
      "signature": "...",  # 0号虚拟子账户对应的api_api_secret签名的字符串
      "payload": {
         "id": [0],  # 虚拟子账户id
         "platforms": ["gate_spot", "binance_spot"],  # 订阅的平台
         "symbols": ["BTCFDUSD", "SOLFDUSD"],  # 订阅的交易对
         "strategy_id": "...",  # 订阅的子账户id
         "time_interval": 5  # 更新的事件间隔
      }
   }
   订阅成功回复格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "pos",  # 消息对应的频道
      "e": "subscribe",  # 消息对应的事件
      "r": {
         "s":"success"  # 订阅状态
      }  # 订阅结果
   }
   持仓变动推送格式
   {
      "ts": 1743238144566,  # 消息的出网时间
      "c": "pos",  # 消息对应的频道
      "e": "update",  # 消息对应的事件
      "i": -1,  #  消息对应的虚拟子账户id
      "p": "binance_spot",  # 持仓对应的平台
      "a": "1038",  # 消息对应的子账户id
      "cs": 1743238144565,  # 消息创建的时间
      "r": {
         "s": "BTCFDUSD",  # 交易对名称
         "p": 0.0,  # 持仓量
         "a": 0  # 持仓均价
      }  # 消息的内容
   }
   持仓定时推送格式
   {
      "ts": 1743238144566,  # 消息的出网时间
      "c": "pos",  # 消息对应的频道
      "e": "scheduled_update",  # 消息对应的事件
      "i": -1,  #  消息对应的虚拟子账户id
      "p": "binance_spot",  # 持仓对应的平台
      "a": "1038",  # 消息对应的子账户id
      "cs": 1743238144565,  # 消息创建的时间
      "r": [
         {
            "s": "BTCFDUSD",  # 交易对名称
            "p": 0.0,  # 持仓量
            "a": 0  # 持仓均价
         },
         {
            "s": "SOLFDUSD",  # 交易对名称
            "p": 0.046,  # 持仓量
            "a": 128.39773660436853  # 持仓均价
         }
      ]  # 消息的内容
   }
   ```

4. 代码示例
   ```python
   # coding: utf-8
   import ssl
   import asyncio
   import websockets
   import json
   import time
   import base64
   import hmac
   import hashlib
   import requests

   url = "https://api.tzquant.top/api/v1/get_cert"

   def generate_signature(params: dict, secret_key: str) -> str:
      """
      :param params:  request params dict
      :param secret_key:  secret key
      :return:  signature
      """
      filtered_params = {k: v for k, v in params.items() if v is not None}
      query_string = '&'.join([f"{key}={value}" for key, value in sorted(filtered_params.items())])
      signature = hmac.new(secret_key.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
      return signature
      
   api_key = "..."     # 虚拟子账户的key
   secret_key = "..."  # 虚拟子账户的secret
   
   params = {
      "timestamp": int(time.time() * 1000),
   }
   
   signature = generate_signature(params, secret_key)
   params["signature"] = signature
   
   headers = {
      "X-MBX-APIKEY": api_key,
      "Content-Type": "application/json"
   }
   
   response = requests.post(
      url,
      headers=headers,
      json=params,
      timeout=5
   )
   
   result = response.json()
   cert_base64 = result['data']['content']
   cert_pem = base64.b64decode(cert_base64).decode("utf-8")  # cert_pem即为获取的证书

   ssl_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
   ssl_context.load_verify_locations(cadata=cert_pem)  # 从内存加载证书


   async def connect_and_receive(uri, message):
      while True:
         try:
            async with websockets.connect(uri, ssl=ssl_context) as websocket:
               print(f"Connected to {uri}")

               # 发送订阅请求
               await websocket.send(json.dumps(message))
               print(f"Sent: {message}")

               # 持续接收数据
               async for response in websocket:
                  print(f"Received from {uri}: {response}")
         except Exception as e:
            print(f"Connection to {uri} failed: {e}. Retrying...")
            await asyncio.sleep(5)  # 重连间隔

   async def main():
      current_time = int(time.time() * 1000)
      request_data = {
         'timestamp': str(current_time)
      }
      signature = generate_signature(request_data)
      data = {
         "time_ms": current_time,
         "channel": "pos",  # 持仓频道
         "event": 'subscribe',  # 事件为订阅
         "payload": {
            "id": [-1],  # 订阅虚拟子账户id为-1
            "platforms": ["gate_spot", "binance_spot"],  # 订阅平台为gate_spot和binance_spot
            "symbols": ["BTCFDUSD", "SOLFDUSD"],  # 订阅交易对为BTCFDUSD和SOLFDUSD
            "strategy_id": "your_strategy_id",
            "time_interval": 5  # 更新事件间隔为5s
         },
         "api_key": "your_api_key",
         "signature": signature
      }
      await connect_and_receive("wss://ip:port", data)

   if __name__ == "__main__":
      asyncio.run(main())

   ```

5. 注意事项

   time_interval参数的作用是在订阅的交易对不交易也会按照这个时间间隔进行推送持仓量

###### 成交记录频道

1. 主要参数介绍

| 参数名       | 参数类型   | 参数解释                                                       |
|:----------|:-------|:-----------------------------------------------------------|
| time_ms   | number | 消息的创建时间戳，单位为ms，需和签名使用的时间戳一致                                |
| channel   | string | 需要订阅的频道                                                    |
| event     | string | 订阅事件如果需订阅为subscribe，退订则为unsubscribe（update为服务器推送的事件订阅时不使用） |
| api_key   | string | 网站申请的虚拟子账户的key，需和payload参数内的虚拟子账户编号对应                      |
| signature | string | 使用time_ms参数进行签名过后的字符串用于服务器鉴权                               |
| payload   | string | 订阅的详细信息                                                    |

2. payload内详细参数介绍

| 参数名           | 参数类型         | 参数解释                                             |
|:--------------|:-------------|:-------------------------------------------------|
| id            | list[number] | 虚拟子账户id（只需填一个虚拟子账户id）                            |
| platforms     | list[string] | 需要订阅的平台，枚举详情见通用参数枚举定义                            |
| symbols       | list[string] | 需要订阅的交易对，枚举详情见通用参数枚举定义，可使用all订阅platforms对应的所有交易对 |
| strategy_id   | string       | api_key对应的子账户编号                                  |

3. 订阅消息和更新消息解释
   ```text
   订阅成交记录消息格式
   {
      "time_ms": 1736409306376,  # 消息创建时间
      "channel": "usertrades",  # 订阅频道
      "event": "subscribe",  # 订阅事件
      "api_key": "...",  # 0号虚拟子账户对应的api_key
      "signature": "...",  # 0号虚拟子账户对应的api_api_secret签名的字符串
      "payload": {
         "id": [0],  # 虚拟子账户id
         "platforms": ["gate_spot", "binance_spot"],  # 订阅的平台
         "symbols": ["BTCFDUSD", "SOLFDUSD"],  # 订阅的交易对
         "strategy_id": "..."  # 订阅的子账户id
      }
   }
   订阅成功回复格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "usertrades",  # 消息对应的频道
      "e": "subscribe",  # 消息对应的事件
      "r": {
         "s":"success"  # 订阅状态
      }  # 订阅结果
   }
   推送格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "usertrades",  # 消息对应的频道
      "e": "update",  # 消息对应的事件
      "i": -1, # 消息对应的虚拟子账户id
      "p": "binance_spot",  # 成交记录对应的平台
      "cs": 1736409306375,  # 消息创建时间
      "a": "1038",  # 消息对应的子账户id
      "r": {
         "s": "BTCFDUSD",  # 成交的交易对
         "p": 59043.875,  # 成交价
         "sz": 0.0001,  # 成交量
         "r": "maker",  # 交易角色
         "d": "buy",  # 交易方向
         "fo": 0.2,  # 手续费(未转换成usdt)
         "f": 0.03,  # 手续费(转换成usdt)
         "t": 1324156487987,  # 成交id
         "o": 457851156545615,  # 订单id
         "pi": 1324156487986,  # 上一笔成交id，用于判断是否遗漏成交
         "ps": 0.2,  # 成交之后的持仓
         "pl": 15.69,  # 此交易对总利润
         "l": "t-300-1",  # 订单备注
         "ts": 1724311837263  # 成交时间
     }
   }
   ```

4. 代码示例
   ```python
   # coding: utf-8
   import ssl
   import asyncio
   import websockets
   import json
   import time
   import base64
   import hmac
   import hashlib
   import requests

   url = "https://api.tzquant.top/api/v1/get_cert"

   def generate_signature(params: dict, secret_key: str) -> str:
      """
      :param params:  request params dict
      :param secret_key:  secret key
      :return:  signature
      """
      filtered_params = {k: v for k, v in params.items() if v is not None}
      query_string = '&'.join([f"{key}={value}" for key, value in sorted(filtered_params.items())])
      signature = hmac.new(secret_key.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
      return signature
      
   api_key = "..."     # 虚拟子账户的key
   secret_key = "..."  # 虚拟子账户的secret
   
   params = {
      "timestamp": int(time.time() * 1000),
   }
   
   signature = generate_signature(params, secret_key)
   params["signature"] = signature
   
   headers = {
      "X-MBX-APIKEY": api_key,
      "Content-Type": "application/json"
   }
   
   response = requests.post(
      url,
      headers=headers,
      json=params,
      timeout=5
   )
   
   result = response.json()
   cert_base64 = result['data']['content']
   cert_pem = base64.b64decode(cert_base64).decode("utf-8")  # cert_pem即为获取的证书

   ssl_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
   ssl_context.load_verify_locations(cadata=cert_pem)  # 从内存加载证书


   async def connect_and_receive(uri, message):
      while True:
         try:
            async with websockets.connect(uri, ssl=ssl_context) as websocket:
               print(f"Connected to {uri}")

               # 发送订阅请求
               await websocket.send(json.dumps(message))
               print(f"Sent: {message}")

               # 持续接收数据
               async for response in websocket:
                  print(f"Received from {uri}: {response}")
         except Exception as e:
            print(f"Connection to {uri} failed: {e}. Retrying...")
            await asyncio.sleep(5)  # 重连间隔

   async def main():
      current_time = int(time.time() * 1000)
      request_data = {
         'timestamp': str(current_time)
      }
      signature = generate_signature(request_data)
      data = {
         "time_ms": current_time,
         "channel": "usertrades",  # 成交记录频道
         "event": 'subscribe',  # 事件为订阅
         "payload": {
            "id": [-1],  # 订阅虚拟子账户id为-1
            "platforms": ["gate_spot", "binance_spot"],  # 订阅平台为gate_spot和binance_spot
            "symbols": ["BTCFDUSD", "SOLFDUSD"],  # 订阅交易对为BTCFDUSD和SOLFDUSD
            "strategy_id": "your_strategy_id"
         },
         "api_key": "your_api_key",
         "signature": signature
      }
      await connect_and_receive("wss://ip:port", data)

   if __name__ == "__main__":
      asyncio.run(main())

   ```

5. 注意事项

    1. 成交记录只会在交易对成交之后才会推送，不会定时推送其他的消息，可根据pre_trade_id判断中间是否缺少记录

    2. pre_trade_id为上次成交的id，如果是第一条则为0，可配合rest服务的获取最近成交进行回补缺少的记录

###### 挂单列表频道

1. 主要参数介绍

| 参数名       | 参数类型   | 参数解释                                                       |
|:----------|:-------|:-----------------------------------------------------------|
| time_ms   | number | 消息的创建时间戳，单位为ms，需和签名使用的时间戳一致                                |
| channel   | string | 需要订阅的频道                                                    |
| event     | string | 订阅事件如果需订阅为subscribe，退订则为unsubscribe（update为服务器推送的事件订阅时不使用） |
| api_key   | string | 网站申请的虚拟子账户的key，需和payload参数内的虚拟子账户编号对应                      |
| signature | string | 使用time_ms参数进行签名过后的字符串用于服务器鉴权                               |
| payload   | string | 订阅的详细信息                                                    |

2. payload内详细参数介绍

| 参数名           | 参数类型         | 参数解释                                             |
|:--------------|:-------------|:-------------------------------------------------|
| id            | list[number] | 虚拟子账户id（只需填一个虚拟子账户id）                            |
| platforms     | list[string] | 需要订阅的平台，枚举详情见通用参数枚举定义                            |
| symbols       | list[string] | 需要订阅的交易对，枚举详情见通用参数枚举定义，可使用all订阅platforms对应的所有交易对 |
| strategy_id   | string       | api_key对应的子账户编号                                  |

3. 订阅消息和更新消息解释
   ```text
   订阅挂单列表消息格式格式
   {
      "time_ms": 1736409306376,  # 消息创建时间
      "channel": "orders",  # 订阅频道
      "event": "subscribe",  # 订阅事件
      "api_key": "...",  # 0号虚拟子账户对应的api_key
      "signature": "...",  # 0号虚拟子账户对应的api_api_secret签名的字符串
      "payload": {
         "id": [0],  # 虚拟子账户id
         "platforms": ["gate_spot", "binance_spot"],  # 订阅的平台
         "symbols": ["BTCFDUSD", "SOLFDUSD"],  # 订阅的交易对
         "strategy_id": "..."  # 订阅的子账户id
      }
   }
   订阅成功回复格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "orders",  # 消息对应的频道
      "e": "subscribe",  # 消息对应的事件
      "r": {
         "s":"success"  # 订阅状态
      }  # 订阅结果
   }
   挂单列表变动推送格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "orders",  # 消息对应的频道
      "e": "update",  # 消息对应的事件
      "i": -1, # 消息对应的虚拟子账户id
      "p": "binance_spot",  # 成交记录对应的平台
      "cs": 1736409306375,  # 消息创建时间
      "a": "1038",  # 消息对应的子账户id
      "r": {
         "s": "BTCFDUSD",  # 交易对
         "o": 9913493159,  # 订单id
         "t": "gtc",  # 订单类型
         "d": "sell",  # 买卖方向
         "st": "open",  # 订单状态
         "p": "60909.36000000",  # 订单价格
         "v": "0.03284000",  # 订单数量
         "tr": "0.00000000",  # 订单已成交数量
         "l": "t-200-0-1",  # 订单备注
         "cs": 1728632380269  # 订单创建时间
      }
   }
   挂单列表定时推送格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "orders",  # 消息对应的频道
      "e": "scheduled_update",  # 消息对应的事件
      "i": -1, # 消息对应的虚拟子账户id
      "p": "binance_spot",  # 成交记录对应的平台
      "cs": 1736409306375,  # 消息创建时间
      "a": "1038",  # 消息对应的子账户id
      "r": {
         "b": [],  # 消息对应的平台下买方所有订阅的交易对挂单
         "s": [
            {
               "s": "BTCFDUSD",  # 交易对
               "o": 9913493159,  # 订单id
               "t": "gtc",  # 订单类型
               "d": "sell",  # 买卖方向
               "st": "open",  # 订单状态
               "p": "60909.36000000",  # 订单价格
               "v": "0.03284000",  # 订单数量
               "tr": "0.00000000",  # 订单已成交数量
               "l": "t-200-0-1",  # 订单备注
               "cs": 1728632380269  # 订单创建时间
            }
         ]  # 消息对应的平台下卖方所有订阅的交易对挂单
      }
   }
   ```

4. 代码示例
   ```python
   # coding: utf-8
   import ssl
   import asyncio
   import websockets
   import json
   import time
   import base64
   import hmac
   import hashlib
   import requests

   url = "https://api.tzquant.top/api/v1/get_cert"

   def generate_signature(params: dict, secret_key: str) -> str:
      """
      :param params:  request params dict
      :param secret_key:  secret key
      :return:  signature
      """
      filtered_params = {k: v for k, v in params.items() if v is not None}
      query_string = '&'.join([f"{key}={value}" for key, value in sorted(filtered_params.items())])
      signature = hmac.new(secret_key.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
      return signature
      
   api_key = "..."     # 虚拟子账户的key
   secret_key = "..."  # 虚拟子账户的secret
   
   params = {
      "timestamp": int(time.time() * 1000),
   }
   
   signature = generate_signature(params, secret_key)
   params["signature"] = signature
   
   headers = {
      "X-MBX-APIKEY": api_key,
      "Content-Type": "application/json"
   }
   
   response = requests.post(
      url,
      headers=headers,
      json=params,
      timeout=5
   )
   
   result = response.json()
   cert_base64 = result['data']['content']
   cert_pem = base64.b64decode(cert_base64).decode("utf-8")  # cert_pem即为获取的证书

   ssl_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
   ssl_context.load_verify_locations(cadata=cert_pem)  # 从内存加载证书


   async def connect_and_receive(uri, message):
      while True:
         try:
            async with websockets.connect(uri, ssl=ssl_context) as websocket:
               print(f"Connected to {uri}")

               # 发送订阅请求
               await websocket.send(json.dumps(message))
               print(f"Sent: {message}")

               # 持续接收数据
               async for response in websocket:
                  print(f"Received from {uri}: {response}")
         except Exception as e:
            print(f"Connection to {uri} failed: {e}. Retrying...")
            await asyncio.sleep(5)  # 重连间隔


   async def main():
      current_time = int(time.time() * 1000)
      request_data = {
         'timestamp': str(current_time)
      }
      signature = generate_signature(request_data)
      data = {
         "time_ms": current_time,
         "channel": "orders",  # 挂单列表频道
         "event": 'subscribe',  # 事件为订阅
         "payload": {
            "id": [-1],  # 订阅虚拟子账户id为-1
            "platforms": ["gate_spot", "binance_spot"],  # 订阅平台为gate_spot和binance_spot
            "symbols": ["BTCFDUSD", "SOLFDUSD"],  # 订阅交易对为BTCFDUSD和SOLFDUSD
            "strategy_id": "your_strategy_id"
         },
         "api_key": "your_api_key",
         "signature": signature
      }
      await connect_and_receive("wss://ip:port", data)

   if __name__ == "__main__":
      asyncio.run(main())

   ```

5. 注意事项

    1. 挂单列表变动推送只会推送此次变动的订单，订单状态有三种：open（订单创建）, update（订单更新）, finish（订单完全成交或者取消）。

    2. 挂单列表定时推送的买卖方是已经排序过的，买方挂单优先按照价格从小到达，价格相同按照时间从大到小排序；卖方挂单则是优先按照价格从大到小排序，价格相同则按时间从大到小排序

###### 币种余额频道

1. 主要参数介绍

| 参数名       | 参数类型   | 参数解释                                                       |
|:----------|:-------|:-----------------------------------------------------------|
| time_ms   | number | 消息的创建时间戳，单位为ms，需和签名使用的时间戳一致                                |
| channel   | string | 需要订阅的频道                                                    |
| event     | string | 订阅事件如果需订阅为subscribe，退订则为unsubscribe（update为服务器推送的事件订阅时不使用） |
| api_key   | string | 网站申请的虚拟子账户的key，需和payload参数内的虚拟子账户编号对应                      |
| signature | string | 使用time_ms参数进行签名过后的字符串用于服务器鉴权                               |
| payload   | string | 订阅的详细信息                                                    |

2. payload内详细参数介绍

| 参数名           | 参数类型         | 参数解释                                             |
|:--------------|:-------------|:-------------------------------------------------|
| id            | list[number] | 虚拟子账户id（只需填一个虚拟子账户id）                            |
| platforms     | list[string] | 需要订阅的平台，枚举详情见通用参数枚举定义                            |
| symbols       | list[string] | 需要订阅的交易对，枚举详情见通用参数枚举定义，可使用all订阅platforms对应的所有交易对 |
| strategy_id   | string       | api_key对应的子账户编号                                  |
| time_interval | number       | 余额更新间隔时间单位为s，即订阅的交易对不交易也会在此间隔内进行推送一次             |

3. 订阅消息和更新消息解释
   ```text
   订阅币种余额消息格式
   {
      "time_ms": 1736409306376,  # 消息创建时间
      "channel": "balances",  # 订阅频道
      "event": "subscribe",  # 订阅事件
      "api_key": "...",  # 0号虚拟子账户对应的api_key
      "signature": "...",  # 0号虚拟子账户对应的api_api_secret签名的字符串
      "payload": {
         "id": [0],  # 虚拟子账户id
         "platforms": ["gate_spot", "binance_spot"],  # 订阅的平台
         "currencys": ["BTC", "SOL"],  # 订阅的币种
         "strategy_id": "...",  # 订阅的子账户id
         "time_interval": 5  # 更新的事件间隔
      }
   }
   订阅成功回复格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "balances",  # 消息对应的频道
      "e": "subscribe",  # 消息对应的事件
      "r": {
         "s":"success"  # 订阅状态
      }  # 订阅结果
   }
   币种余额变动推送格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "balances",  # 消息对应的频道
      "e": "update",  # 消息对应的事件
      "p": "binance_spot",  # 币种余额对应的平台
      "cs": 1736409306375,  # 消息创建时间
      "a": "1038",  # 消息对应的子账户id
      "r": {
         "c": "BTC",  # 币种
         "t": 0.07642,  # 总余额
         "a": 0.07642,  # 可用余额
         "u": 0,  # 此币种对应的未实现盈亏
         "b": 0,  # 此币种借贷了多少(即为应还款数量)
         "i": 0,  # 此币种产生了多少利息(即为应还款利息数量)
         "s": 0  # 通过特定标签买入的余额用于还利息的余额还剩多少
      }
   }
   币种余额定时推送格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "balances",  # 消息对应的频道
      "e": "scheduled_update",  # 消息对应的事件
      "p": "binance_spot",  # 币种余额对应的平台
      "cs": 1736409306375,  # 消息创建时间
      "a": "1038",  # 消息对应的子账户id
      "r": [
         {
            "c": "BTC",  # 币种
            "t": 0.07642,  # 总余额
            "a": 0.07642,  # 可用余额
            "u": 0,  # 此币种对应的未实现盈亏
            "b": 0,  # 此币种借贷了多少(即为应还款数量)
            "i": 0,  # 此币种产生了多少利息(即为应还款利息数量)
            "s": 0  # 通过特定标签买入的余额用于还利息的余额还剩多少
         },
         {
            "c": "SOL",  # 币种
            "t": 0.03859636,  # 总余额
            "a": 0.03859636,  # 可用余额
            "u": 0,  # 此币种对应的未实现盈亏
            "b": 0,  # 此币种借贷了多少(即为应还款数量)
            "i": 0,  # 此币种产生了多少利息(即为应还款利息数量)
            "s": 0  # 通过特定标签买入的余额用于还利息的余额还剩多少
         }
      ]
   }
   ```

4. 代码示例
   ```python
   # coding: utf-8
   import ssl
   import asyncio
   import websockets
   import json
   import time
   import base64
   import hmac
   import hashlib
   import requests

   url = "https://api.tzquant.top/api/v1/get_cert"

   def generate_signature(params: dict, secret_key: str) -> str:
      """
      :param params:  request params dict
      :param secret_key:  secret key
      :return:  signature
      """
      filtered_params = {k: v for k, v in params.items() if v is not None}
      query_string = '&'.join([f"{key}={value}" for key, value in sorted(filtered_params.items())])
      signature = hmac.new(secret_key.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
      return signature
      
   api_key = "..."     # 虚拟子账户的key
   secret_key = "..."  # 虚拟子账户的secret
   
   params = {
      "timestamp": int(time.time() * 1000),
   }
   
   signature = generate_signature(params, secret_key)
   params["signature"] = signature
   
   headers = {
      "X-MBX-APIKEY": api_key,
      "Content-Type": "application/json"
   }
   
   response = requests.post(
      url,
      headers=headers,
      json=params,
      timeout=5
   )
   
   result = response.json()
   cert_base64 = result['data']['content']
   cert_pem = base64.b64decode(cert_base64).decode("utf-8")  # cert_pem即为获取的证书

   ssl_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
   ssl_context.load_verify_locations(cadata=cert_pem)  # 从内存加载证书


   async def connect_and_receive(uri, message):
      while True:
         try:
            async with websockets.connect(uri, ssl=ssl_context) as websocket:
               print(f"Connected to {uri}")

               # 发送订阅请求
               await websocket.send(json.dumps(message))
               print(f"Sent: {message}")

               # 持续接收数据
               async for response in websocket:
                  print(f"Received from {uri}: {response}")
         except Exception as e:
            print(f"Connection to {uri} failed: {e}. Retrying...")
            await asyncio.sleep(5)  # 重连间隔

   async def main():
      current_time = int(time.time() * 1000)
      request_data = {
         'timestamp': str(current_time)
      }
      signature = generate_signature(request_data)
      data = {
         "time_ms": current_time,
         "channel": "balances",  # 持仓频道
         "event": 'subscribe',  # 事件为订阅
         "payload": {
            "id": [-1],  # 订阅虚拟子账户id为-1
            "platforms": ["gate_spot", "binance_spot"],  # 订阅平台为gate_spot和binance_spot
            "symbols": ["BTC", "SOL"],  # 订阅币种为BTC和SOL
            "strategy_id": "your_strategy_id",
            "time_interval": 5  # 更新事件间隔为5s
         },
         "api_key": "your_api_key",
         "signature": signature
      }
      await connect_and_receive("wss://ip:port", data)

   if __name__ == "__main__":
      asyncio.run(main())

   ```

5. 注意事项

    1. binance统一账户binance_swap_u的可用余额都归入的USDT币种之内，只需订阅USDT币种即可获得binance_swap_u的可用余额
    2. gate不论是经典账户还是统一账户gate_swap_u的可用余额也是归入USDT之内，只需订阅USDT币种即可获得gate_swap_u的可用余额
    3. swap_u可用的余额更新间隔为1min
    4. 借贷有关的逻辑为，b字段为此币种借贷了多少数量，如果还款了部分则b字段会减少；i字段为累计了多少利息需要进行还款，如果还了部分利息则会减少；

       s字段为通过特殊备注下单购入的数量，此数量只用于还利息不计入持仓(如果发现此字段的值大于等于产生的利息数量即不用使用特殊备注购入，直接进行还款利息即可，
       如果发现数量小于i字段即需用特殊备注购入一定数量的币用于利息还款)

    5. s字段购入用于还款的特殊备注必须为 t-buyToRepay

###### 余币宝余额频道

1. 主要参数介绍

| 参数名       | 参数类型   | 参数解释                                                       |
|:----------|:-------|:-----------------------------------------------------------|
| time_ms   | number | 消息的创建时间戳，单位为ms，需和签名使用的时间戳一致                                |
| channel   | string | 需要订阅的频道                                                    |
| event     | string | 订阅事件如果需订阅为subscribe，退订则为unsubscribe（update为服务器推送的事件订阅时不使用） |
| api_key   | string | 网站申请的虚拟子账户的key，需和payload参数内的虚拟子账户编号对应                      |
| signature | string | 使用time_ms参数进行签名过后的字符串用于服务器鉴权                               |
| payload   | string | 订阅的详细信息                                                    |

2. payload内详细参数介绍

| 参数名           | 参数类型         | 参数解释                                             |
|:--------------|:-------------|:-------------------------------------------------|
| id            | list[number] | 虚拟子账户id（只需填一个虚拟子账户id）                            |
| platforms     | list[string] | 需要订阅的平台，枚举详情见通用参数枚举定义                            |
| symbols       | list[string] | 需要订阅的交易对，枚举详情见通用参数枚举定义，可使用all订阅platforms对应的所有交易对 |
| strategy_id   | string       | api_key对应的子账户编号                                  |
| time_interval | number       | 余额更新间隔时间单位为s，即订阅的交易对不交易也会在此间隔内进行推送一次             |

3. 订阅消息和更新消息解释
   ```text
   订阅余币宝消息格式
   {
      "time_ms": 1736409306376,  # 消息创建时间
      "channel": "earn",  # 订阅频道
      "event": "subscribe",  # 订阅事件
      "api_key": "...",  # 0号虚拟子账户对应的api_key
      "signature": "...",  # 0号虚拟子账户对应的api_api_secret签名的字符串
      "payload": {
         "id": [0],  # 虚拟子账户id
         "platforms": ["gate_spot", "binance_spot"],  # 订阅的平台
         "currencys": ["BTC", "SOL"],  # 订阅的币种
         "strategy_id": "...",  # 订阅的子账户id
         "time_interval": 5  # 更新的事件间隔
      }
   }
   订阅成功回复格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "earn",  # 消息对应的频道
      "e": "subscribe",  # 消息对应的事件
      "r": {
         "s":"success"  # 订阅状态
      }  # 订阅结果
   }
   余币宝余额定时推送格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "earn",  # 消息对应的频道
      "e": "scheduled_update",  # 消息对应的事件
      "p": "binance_spot",  # 币种余额对应的平台
      "cs": 1736409306375,  # 消息创建时间
      "a": "1038",  # 消息对应的子账户id
      "r": [
         {
            "c": "BTC",  # 币种
            "e": 0.07642,  # 余币宝余额
         },
         {
            "c": "SOL",  # 币种
            "e": 0.03859636,  # 余币宝余额
         }
      ]
   }
   ```

4. 代码示例
   ```python
   # coding: utf-8
   import ssl
   import asyncio
   import websockets
   import json
   import time
   import base64
   import hmac
   import hashlib
   import requests

   url = "https://api.tzquant.top/api/v1/get_cert"

   def generate_signature(params: dict, secret_key: str) -> str:
      """
      :param params:  request params dict
      :param secret_key:  secret key
      :return:  signature
      """
      filtered_params = {k: v for k, v in params.items() if v is not None}
      query_string = '&'.join([f"{key}={value}" for key, value in sorted(filtered_params.items())])
      signature = hmac.new(secret_key.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
      return signature
      
   api_key = "..."     # 虚拟子账户的key
   secret_key = "..."  # 虚拟子账户的secret
   
   params = {
      "timestamp": int(time.time() * 1000),
   }
   
   signature = generate_signature(params, secret_key)
   params["signature"] = signature
   
   headers = {
      "X-MBX-APIKEY": api_key,
      "Content-Type": "application/json"
   }
   
   response = requests.post(
      url,
      headers=headers,
      json=params,
      timeout=5
   )
   
   result = response.json()
   cert_base64 = result['data']['content']
   cert_pem = base64.b64decode(cert_base64).decode("utf-8")  # cert_pem即为获取的证书

   ssl_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
   ssl_context.load_verify_locations(cadata=cert_pem)  # 从内存加载证书


   async def connect_and_receive(uri, message):
      while True:
         try:
            async with websockets.connect(uri, ssl=ssl_context) as websocket:
               print(f"Connected to {uri}")

               # 发送订阅请求
               await websocket.send(json.dumps(message))
               print(f"Sent: {message}")

               # 持续接收数据
               async for response in websocket:
                  print(f"Received from {uri}: {response}")
         except Exception as e:
            print(f"Connection to {uri} failed: {e}. Retrying...")
            await asyncio.sleep(5)  # 重连间隔

   async def main():
      current_time = int(time.time() * 1000)
      request_data = {
         'timestamp': str(current_time)
      }
      signature = generate_signature(request_data)
      data = {
         "time_ms": current_time,
         "channel": "earn",  # 持仓频道
         "event": 'subscribe',  # 事件为订阅
         "payload": {
            "id": [-1],  # 订阅虚拟子账户id为-1
            "platforms": ["gate_spot", "binance_spot"],  # 订阅平台为gate_spot和binance_spot
            "symbols": ["BTC", "SOL"],  # 订阅币种为BTC和SOL
            "strategy_id": "your_strategy_id",
            "time_interval": 5  # 更新事件间隔为5s
         },
         "api_key": "your_api_key",
         "signature": signature
      }
      await connect_and_receive("wss://ip:port", data)

   if __name__ == "__main__":
      asyncio.run(main())

   ```

5. 注意事项

   余币宝现只有现货存在此功能，例如binance_spot和gate_spot，若订阅期货则为0

###### 账户余额频道

1. 主要参数介绍

| 参数名       | 参数类型   | 参数解释                                                       |
|:----------|:-------|:-----------------------------------------------------------|
| time_ms   | number | 消息的创建时间戳，单位为ms，需和签名使用的时间戳一致                                |
| channel   | string | 需要订阅的频道                                                    |
| event     | string | 订阅事件如果需订阅为subscribe，退订则为unsubscribe（update为服务器推送的事件订阅时不使用） |
| api_key   | string | 网站申请的虚拟子账户的key，需和payload参数内的虚拟子账户编号对应                      |
| signature | string | 使用time_ms参数进行签名过后的字符串用于服务器鉴权                               |
| payload   | string | 订阅的详细信息                                                    |

2. payload内详细参数介绍

| 参数名           | 参数类型         | 参数解释                                             |
|:--------------|:-------------|:-------------------------------------------------|
| id            | list[number] | 虚拟子账户id（只需填一个虚拟子账户id）                            |
| platforms     | list[string] | 需要订阅的平台，枚举详情见通用参数枚举定义                            |
| symbols       | list[string] | 需要订阅的交易对，枚举详情见通用参数枚举定义，可使用all订阅platforms对应的所有交易对 |
| strategy_id   | string       | api_key对应的子账户编号                                  |
| time_interval | number       | 余额更新间隔时间单位为s，即订阅的交易对不交易也会在此间隔内进行推送一次             |

3. 订阅消息和更新消息解释
   ```text
   订阅账户余额消息格式
   {
      "time_ms": 1736409306376,  # 消息创建时间
      "channel": "assets",  # 订阅频道
      "event": "subscribe",  # 订阅事件
      "api_key": "...",  # 0号虚拟子账户对应的api_key
      "signature": "...",  # 0号虚拟子账户对应的api_api_secret签名的字符串
      "payload": {
         "id": [0],  # 虚拟子账户id
         "platforms": ["gate", "binance"],  # 订阅的交易所
         "strategy_id": "...",  # 订阅的子账户id
         "time_interval": 5  # 更新的事件间隔
      }
   }
   订阅成功回复格式
   {
      "ts": 1736409306376,  # 消息出网时间
      "c": "assets",  # 消息对应的频道
      "e": "subscribe",  # 消息对应的事件
      "r": {
         "s":"success"  # 订阅状态
      }  # 订阅结果
   }
   账户余额定时推送格式
   {
      "ts": 1743242015911,  # 消息出网时间
      "c": "assets",  # 消息对应的频道
      "e": "scheduled_update",  # 消息对应的事件
      "cs": 1743242015910,  # 消息创建时间
      "a": "1038",  # 消息对应的子账户id
      "r": {
         "p": "binance",  # 交易所
         "t": 27120.62277903  # 交易所的总余额
      }
   }
   ```

4. 代码示例
   ```python
   # coding: utf-8
   import ssl
   import asyncio
   import websockets
   import json
   import time
   import base64
   import hmac
   import hashlib
   import requests

   url = "https://api.tzquant.top/api/v1/get_cert"

   def generate_signature(params: dict, secret_key: str) -> str:
      """
      :param params:  request params dict
      :param secret_key:  secret key
      :return:  signature
      """
      filtered_params = {k: v for k, v in params.items() if v is not None}
      query_string = '&'.join([f"{key}={value}" for key, value in sorted(filtered_params.items())])
      signature = hmac.new(secret_key.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha256).hexdigest()
      return signature
      
   api_key = "..."     # 虚拟子账户的key
   secret_key = "..."  # 虚拟子账户的secret
   
   params = {
      "timestamp": int(time.time() * 1000),
   }
   
   signature = generate_signature(params, secret_key)
   params["signature"] = signature
   
   headers = {
      "X-MBX-APIKEY": api_key,
      "Content-Type": "application/json"
   }
   
   response = requests.post(
      url,
      headers=headers,
      json=params,
      timeout=5
   )
   
   result = response.json()
   cert_base64 = result['data']['content']
   cert_pem = base64.b64decode(cert_base64).decode("utf-8")  # cert_pem即为获取的证书

   ssl_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
   ssl_context.load_verify_locations(cadata=cert_pem)  # 从内存加载证书


   async def connect_and_receive(uri, message):
      while True:
         try:
            async with websockets.connect(uri, ssl=ssl_context) as websocket:
               print(f"Connected to {uri}")

               # 发送订阅请求
               await websocket.send(json.dumps(message))
               print(f"Sent: {message}")

               # 持续接收数据
               async for response in websocket:
                  print(f"Received from {uri}: {response}")
         except Exception as e:
            print(f"Connection to {uri} failed: {e}. Retrying...")
            await asyncio.sleep(5)  # 重连间隔

   async def main():
      current_time = int(time.time() * 1000)
      request_data = {
         'timestamp': str(current_time)
      }
      signature = generate_signature(request_data)
      data = {
         "time_ms": current_time,
         "channel": "assets",  # 持仓频道
         "event": 'subscribe',  # 事件为订阅
         "payload": {
            "id": [-1],  # 订阅虚拟子账户id为-1
            "platforms": ["gate", "binance"],  # 订阅交易所为gate_spot和binance_spot
            "strategy_id": "your_strategy_id",
            "time_interval": 5  # 更新事件间隔为5s
         },
         "api_key": "your_api_key",
         "signature": signature
      }
      await connect_and_receive("wss://ip:port", data)

   if __name__ == "__main__":
      asyncio.run(main())

   ```

5. 注意事项

   交易所余额推送订阅的platforms参数的枚举只有binance和gate

###### ws推送服务限频说明

ws服务端会对每个ip每分钟的请求次数做限频操作，一分钟之内请求次数为1200次

### 虚拟子账户功能说明

1. 虚拟子账户的功能目的为每个虚拟子账户的交易对有各自的持仓量和利润，对于策略而言可以提高资金利用率，不用在账户之间进行频繁转账
2. 虚拟子账户根据下单备注进行区分，具体格式为t-子账户编号-虚拟子账户编号-...
3. 虚拟子账户编号为-1即为主账户，包含所有虚拟子账户的持仓和利润
4. 如果下单不按照规则进行下单则会默认归入0号子账户

### 现货借贷和余币宝等余额操作说明

1. 由于现货的持仓即交易对的余额，为了统一规则，柜台服务显示的现货持仓为从柜台启动之后所有成交记录计算的持仓，因此不等于此币种有多少余额
2. 现货的借贷等操作会影响柜台使用成交记录计算的持仓，目前只支持借贷、扣息和站如转出操作，其他操作则会导致柜台服务计算的持仓量出错
3. 如果需要知道现货的币种余额可订阅ws服务的币种余额频道来知道币种余额