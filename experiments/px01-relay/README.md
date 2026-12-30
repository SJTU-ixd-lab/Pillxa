# PX01 串口转发工具

独立运行的电脑端实验工具。仅适配实现 PX01 的测试固件，默认不运行。无需修改已有 API、数据库、App、生产设备协议或部署工作流。没有驱动电机的指令。

## 使用

在本目录独立 Python 环境运行以下命令。需要 Python 3.10+、OpenSSH、pyserial 和 cryptography。先核验 SSH 主机指纹并配置有权调用签名服务的 SSH 别名。示例名称和端口均为占位符。公钥由部署方另行提供，原始 Ed25519 公钥为 32 字节。不要提交设备标识、主机信息或密钥。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s . -p test_relay.py
python -m serial.tools.list_ports
python relay.py --host signer-alias --public /path/to/public.bin --check /path/to/uid_hash.txt
python relay.py --host signer-alias --public /path/to/public.bin --port COM5
```

串口 115200 8N1，无流控。先启动转发再复位。只转发严格匹配的请求，按键事件只在本地显示。SSH 固定执行远端 /usr/bin/python3 -I /opt/pillxa-signer/request.py，标准输入为请求行，标准输出为原始令牌。服务不可用或验证失败时不向串口回写。Ctrl+C 退出。

## 接口约定

请求为 ASCII 单行 `REQ <uid_hash> <nonce>\n`。两个字段分别为 64 位、32 位小写十六进制文本。请求中的随机数来自设备。回复为 124 字节令牌转为 248 位小写十六进制文本，末尾单个 LF。

| 字节序号（起始为 0） | 内容 |
|---|---|
| 0–3 | ASCII PX01 |
| 4–35 | UID 摘要 |
| 36–51 | 本轮随机挑战 |
| 52–59 | Unix 秒，无符号大端 |
| 60–123 | Ed25519 签名，覆盖前 60 字节 |

设备须独立验签并检查挑战有效期。签名不隐藏字段。该实验不提供设备私钥证明，也不替代安全启动。
