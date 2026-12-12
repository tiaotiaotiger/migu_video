import os
import requests
import json
import time
import random
import hashlib
from datetime import datetime

headers = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "Origin": "https://m.miguvideo.com",
    "Pragma": "no-cache",
    "Referer": "https://m.miguvideo.com/",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
    "Support-Pendant": "1",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 Edg/145.0.0.0",
    "appCode": "miguvideo_default_h5",
    "appId": "miguvideo",
    "channel": "H5",
    "sec-ch-ua": "\"Chromium\";v=\"145\", \"Microsoft Edge\";v=\"145\", \"Not.A/Brand\";v=\"99\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"Windows\"",
    "terminalId": "h5"
}

"""
lives = ['央视', '卫视', '地方', '体育', '影视', '少儿', '新闻', '教育', '纪实']
LIVE = {
    '热门': 'e7716fea6aa1483c80cfc10b7795fcb8',
    '体育': '7538163cdac044398cb292ecf75db4e0',
    '央视': '1ff892f2b5ab4a79be6e25b69d2f5d05',
    '卫视': '0847b3f6c08a4ca28f85ba5701268424',
    '地方': '855e9adc91b04ea18ef3f2dbd43f495b',
    '影视': '10b0d04cb23d4ac5945c4bc77c7ac44e',
    '新闻': 'c584f67ad63f4bc983c31de3a9be977c',
    '教育': 'af72267483d94275995a4498b2799ecd',
    '熊猫': 'e76e56e88fff4c11b0168f55e826445d',
    '综艺': '192a12edfef04b5eb616b878f031f32f',
    '少儿': 'fc2f5b8fd7db43ff88c4243e731ecede',
    '纪实': 'e1165138bdaa44b9a3138d74af6c6673'
}
"""
lives = ['央视', '卫视']
LIVE = {
    '央视': '1ff892f2b5ab4a79be6e25b69d2f5d05',
    '卫视': '0847b3f6c08a4ca28f85ba5701268424'
}
PID_NOT = {
    "608807419", "608807416", "609006446", "609006476",
    "609154345", "609006450", "884121956", "708869532",
}

path = 'mig.m3u'
channels_pid_json = "channels_pid.json"
appVersion = "2600034600"

# ---------- Apipost 凭证：仅 TOKEN / CLIENT_ID / MACHINE / WORKSPACE_ID 走环境变量 ----------
# 本地：$env:APIPOST_TOKEN="..." ；Actions：Settings → Secrets → workflow env 注入
def _env(name, default=""):
    return os.environ.get(name, default).strip()


APIPOST_TOKEN = _env("APIPOST_TOKEN")
APIPOST_CLIENT_ID = _env("APIPOST_CLIENT_ID")
APIPOST_MACHINE = _env("APIPOST_MACHINE")
APIPOST_WORKSPACE_ID = _env("APIPOST_WORKSPACE_ID")


def _apipost_referer():
    return f"https://workspace.apipost.net/{APIPOST_WORKSPACE_ID}/apis"


def _require_apipost_creds():
    missing = [
        k for k, v in (
            ("APIPOST_TOKEN", APIPOST_TOKEN),
            ("APIPOST_CLIENT_ID", APIPOST_CLIENT_ID),
            ("APIPOST_MACHINE", APIPOST_MACHINE),
            ("APIPOST_WORKSPACE_ID", APIPOST_WORKSPACE_ID),
        ) if not v
    ]
    if missing:
        raise RuntimeError(
            "缺少 Apipost 环境变量: " + ", ".join(missing)
            + "。请在本地设置或在 GitHub Actions Secrets + workflow env 中配置。"
        )


# ---------- HTTP：Session 复用连接（program-sc + Apipost）----------
_http_session = None


def _get_http_session():
    global _http_session
    if _http_session is None:
        _http_session = requests.Session()
    return _http_session


# ---------- Apipost 代理请求体：静态骨架只建一份，每次只换 header/query/url ----------
_PROJECT_REQUEST_STATIC_TAIL = {
    "body": {"parameter": []},
    "cookie": {"parameter": []},
    "auth": {"type": "noauth"},
    "pre_tasks": [],
    "post_tasks": [],
}

_COLLECTION_REQUEST_STATIC_TAIL = {
    "auth": {"type": "inherit"},
    "body": {
        "mode": "None",
        "parameter": [],
        "raw": "",
        "raw_parameter": [],
        "raw_schema": {"type": "object"},
        "binary": None,
    },
    "pre_tasks": [],
    "post_tasks": [],
    "cookie": {"parameter": [], "cookie_encode": 1},
    "restful": {"parameter": []},
    "tabs_default_active_key": "query",
}

_COLLECTION_ITEM_META = {
    "target_id": "3c5fd6a9786002",
    "target_type": "api",
    "parent_id": "0",
    "name": "MIGU",
    "parents": [],
    "method": "GET",
    "protocol": "http/1.1",
    "pre_url": "",
}

_STATIC_OPTION_ENV = {
    "env_id": "1",
    "env_name": "默认环境",
    "env_pre_url": "",
    "env_pre_urls": {
        "1": {"server_id": "1", "name": "默认服务", "sort": 1000, "uri": ""},
        "default": {"server_id": "1", "name": "默认服务", "sort": 1000, "uri": ""},
    },
    "environment": {},
}

_STATIC_OPTION_COOKIES = {"switch": 1, "data": []}

_STATIC_OPTION_SYSTEM_CONFIGS = {
    "send_timeout": 0,
    "auto_redirect": -1,
    "max_redirect_time": 5,
    "auto_gen_mock_url": -1,
    "request_param_auto_json": -1,
    "proxy": {
        "type": 2,
        "envfirst": 1,
        "bypass": [],
        "protocols": ["http"],
        "auth": {"authenticate": -1, "host": "", "username": "", "password": ""},
    },
    "ca_cert": {"open": -1, "path": "", "base64": ""},
    "client_cert": {},
}

_STATIC_CUSTOM_FUNCTIONS = {}


def _build_apipost_body(header_parameter, query_parameter, url):
    project_request = {
        "header": {"parameter": header_parameter},
        "query": {"parameter": query_parameter},
        **_PROJECT_REQUEST_STATIC_TAIL,
    }
    collection_request = {
        "header": {"parameter": header_parameter},
        "query": {"parameter": query_parameter, "query_add_equal": 1},
        **_COLLECTION_REQUEST_STATIC_TAIL,
    }
    collection_item = {
        **_COLLECTION_ITEM_META,
        "request": collection_request,
        "url": url,
    }
    return {
        "option": {
            "scene": "http_request",
            "lang": "zh-cn",
            "globals": {},
            "project": {"request": project_request},
            "env": _STATIC_OPTION_ENV,
            "cookies": _STATIC_OPTION_COOKIES,
            "system_configs": _STATIC_OPTION_SYSTEM_CONFIGS,
            "custom_functions": _STATIC_CUSTOM_FUNCTIONS,
            "collection": [collection_item],
            "database_configs": {},
        },
        "test_events": [
            {
                "type": "api",
                "data": {
                    "target_id": "3c5fd6a9786002",
                    "project_id": "57a21612a051000",
                    "parent_id": "0",
                    "target_type": "api",
                },
            }
        ],
    }


def format_date_ymd():
    current_date = datetime.now()
    return f"{current_date.year}{current_date.month:02d}{current_date.day:02d}"


def writefile(path, content):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)


def write_channels_pid_json(out_path, mapping):
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, ensure_ascii=False, indent=4)


def md5(text):
    md5_obj = hashlib.md5()
    md5_obj.update(text.encode('utf-8'))
    return md5_obj.hexdigest()


def getSaltAndSign(pid):
    timestamp = str(int(time.time() * 1000))
    random_num = random.randint(0, 999999)
    salt = f"{random_num:06d}25"
    suffix = "2cac4f2c6c3346a5b34e085725ef7e33migu" + salt[:4]
    app_t = timestamp + pid + appVersion[:8]
    sign = md5(md5(app_t) + suffix)
    return {
        "salt": salt,
        "sign": sign,
        "timestamp": timestamp
    }


def _play_url_from_response(resp_data):
    """从 playurl 响应中取出 url 与 urlInfo。"""
    url_info = (resp_data.get("body") or {}).get("urlInfo") or {}
    return url_info.get("url"), url_info


def _http_debug_enabled():
    """环境变量 MIGU_DEBUG_HTTP=1/true/yes/on 时打印每个频道的请求与解析后的响应。"""
    return os.environ.get("MIGU_DEBUG_HTTP", "").strip().lower() in ("1", "true", "yes", "on")


def _http_debug_max_chars():
    """响应/大段文本最大打印字符数；MIGU_DEBUG_HTTP_MAX=0 表示不截断（日志可能极大）。"""
    try:
        return int(os.environ.get("MIGU_DEBUG_HTTP_MAX", "12000"))
    except ValueError:
        return 12000


class PlayurlDenied(Exception):
    """MG返回版权/地域等策略码，无播放地址；换 rateType 重试无效。"""


def _is_playurl_denied_by_policy(resp_data):
    """是否为MG明确拒绝取流（非网络/解析错误）。"""
    if not isinstance(resp_data, dict):
        return False
    if resp_data.get("rid") == "COPYRIGHT_SHIELD_INVALID":
        return True
    if str(resp_data.get("code", "")) == "403" and resp_data.get("playCode") == "403001006":
        return True
    return False


def _format_playurl_denial(resp_data):
    msg = (resp_data or {}).get("message") or "不可获取播放地址"
    rid = (resp_data or {}).get("rid", "")
    return (
        f"{msg} [rid={rid}] "
        f"（MG版权/地域策略；海外或机房出口 IP 常见，与清晰度 rateType 无关，换档重试无效。）"
    )


def _emit_http_debug_block(heading, text):
    if not _http_debug_enabled():
        return
    total = len(text)
    mx = _http_debug_max_chars()
    if mx <= 0 or total <= mx:
        print(f"========== {heading} (长度 {total}) ==========\n{text}\n==========\n")
    else:
        print(
            f"========== {heading} (长度 {total}，已截断至 {mx}；设 MIGU_DEBUG_HTTP_MAX=0 可全量) ==========\n"
            f"{text[:mx]}\n...(截断)\n==========\n"
        )


def get_content(pid, rate_type=None, http_debug_label=None):
    """
    请求MG playurl。rate_type 为 None 时：广东卫视默认 2，其余默认 3。
    传入具体档位则强制使用该 rateType（用于失败后的清晰度回退）。
    """
    _headers = {
        "accept": "application/json, text/plain, */*",
        "accept-language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
        "apipost-client-id": APIPOST_CLIENT_ID,
        "apipost-language": "zh-cn",
        "apipost-machine": APIPOST_MACHINE,
        "apipost-platform": "Win",
        "apipost-terminal": "web",
        "apipost-token": APIPOST_TOKEN,
        "apipost-version": "8.2.6",
        "cache-control": "no-cache",
        "content-type": "application/json",
        "pragma": "no-cache",
        "priority": "u=1, i",
        "sec-ch-ua": '"Google Chrome";v="145", "Chromium";v="145", "Not A(Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-origin",
        "cookie": f"apipost-token={APIPOST_TOKEN}",
        "Referer": _apipost_referer(),
        "Referrer-Policy": "strict-origin-when-cross-origin"
    }

    # ==================== 默认清晰度 ====================
    if rate_type is not None:
        rateType = str(rate_type)
    elif pid == "608831231":
        rateType = "2"   # 广东卫视默认 rateType=2 更稳定
        print("[特殊处理] 广东卫视 使用 rateType=2")
    else:
        rateType = "3"   # 其它频道默认 720P（非会员常用档位）
    # ====================================================

    client_id = md5(str(int(time.time() * 1000)))

    result = getSaltAndSign(pid)

    # 额外参数
    extra_params_str = "&flvEnable=true&super4k=true"

    URL = (f"https://play.miguvideo.com/playurl/v1/play/playurl?"
           f"sign={result['sign']}&rateType={rateType}&contId={pid}&"
           f"timestamp={result['timestamp']}&salt={result['salt']}{extra_params_str}")

    params_list = URL.split("?")[1].split("&")

    # 构建 Apipost Header
    header_parameter = [
        {"description": "", "field_type": "string", "is_checked": 1, "key": "AppVersion",
         "value": "2600034600", "not_None": 1, "schema": {"type": "string"}, "param_id": "3c60653273e0b3"},
        {"description": "", "field_type": "string", "is_checked": 1, "key": "TerminalId",
         "value": "android", "not_None": 1, "schema": {"type": "string"}, "param_id": "3c6075c1f3e0e1"},
        {"description": "", "field_type": "string", "is_checked": 1, "key": "X-UP-CLIENT-CHANNEL-ID",
         "value": "2600034600-99000-201600010010028", "not_None": 1, "schema": {"type": "string"}, "param_id": "3c60858bb3e10c"},
        {"description": "", "field_type": "string", "is_checked": 1, "key": "ClientId",
         "value": client_id, "not_None": 1, "schema": {"type": "string"}, "param_id": "clientid_new"}
    ]

    # CCTV5 / CCTV5+ 不加 appCode
    if pid not in ["641886683", "641886773"]:
        header_parameter.append({
            "description": "", "field_type": "string", "is_checked": 1, "key": "appCode",
            "value": "miguvideo_default_android", "not_None": 1, "schema": {"type": "string"}, "param_id": "appcode_new"
        })

    # 动态生成 query parameter
    query_parameter = []
    for idx, p in enumerate(params_list):
        if '=' in p:
            k, v = p.split('=', 1)
            query_parameter.append({
                "param_id": f"qp_{idx}",
                "field_type": "string",
                "is_checked": 1,
                "key": k,
                "not_None": 1,
                "value": v,
                "description": ""
            })

    body = _build_apipost_body(header_parameter, query_parameter, URL)

    body_str = json.dumps(body, separators=(",", ":"))
    proxy_url = "https://workspace.apipost.net/proxy/v2/http"

    resp = _get_http_session().post(proxy_url, headers=_headers, data=body_str, timeout=15)
    
    try:
        result = resp.json()
        response_body = result["data"]["data"]["response"]["body"]
        resp_obj = json.loads(response_body)
    except Exception as e:
        print(f"Apipost 返回解析失败: {e}")
        print("原始响应:", resp.text[:500])
        if _http_debug_enabled():
            _emit_http_debug_block(
                f"Apipost 原始 HTTP 文本 (status={resp.status_code})",
                resp.text or "",
            )
        raise

    if _http_debug_enabled():
        tag = http_debug_label or pid
        req_lines = [
            f"频道标识: {tag}  pID={pid}  rateType={rateType}",
            f"MG playurl: {URL}",
            f"经 Apipost 代理: POST {proxy_url}",
            f"Apipost 请求体 JSON 长度: {len(body_str)} 字节",
        ]
        if os.environ.get("MIGU_DEBUG_HTTP_FULL", "").strip().lower() in ("1", "true", "yes", "on"):
            req_lines.append("--- Apipost 请求体 JSON（可能含 token，勿公开日志）---")
            req_lines.append(body_str)
        _emit_http_debug_block(f"[playurl] 请求摘要 / 频道 [{tag}]", "\n".join(req_lines))
        _emit_http_debug_block(
            f"[playurl] 解析后的业务响应 / 频道 [{tag}]",
            json.dumps(resp_obj, ensure_ascii=False, indent=2),
        )

    return resp_obj


def get_content_with_fallback(pid, channel_name=""):
    """
    按清晰度回退取流。广东卫视优先 2，其余优先 3。
    - 策略拒绝（版权/地域）：立即停止，不换档、不重试
    - 业务返回无 url：每个 rateType 只试 1 次，换下一档
    - 网络/解析异常：同一 rateType 最多再试 1 次
    """
    if pid == "608831231":
        rate_candidates = ["2", "3", "1"]
    else:
        rate_candidates = ["3", "2", "1"]

    last_err = None
    for ri, rt in enumerate(rate_candidates):
        # 无 url 不重试同档；仅请求异常时同档再试一次
        for attempt in range(2):
            try:
                time.sleep(0.08 + random.random() * 0.22)
                resp_data = get_content(pid, rate_type=rt, http_debug_label=channel_name or None)
                raw_url, _ = _play_url_from_response(resp_data)
                if raw_url:
                    if ri > 0 or attempt > 0:
                        tag = channel_name or pid
                        print(f"[回退/重试] 频道 [{tag}] rateType={rt} 第{attempt + 1}次 → 拿到播放地址")
                    return resp_data
                if _is_playurl_denied_by_policy(resp_data):
                    raise PlayurlDenied(_format_playurl_denial(resp_data))
                # 有响应但无播放地址：换下一清晰度，不重试本档
                break
            except PlayurlDenied:
                raise
            except Exception as e:
                last_err = e
                tag = channel_name or pid
                print(f"[重试] 频道 [{tag}] rateType={rt} 第{attempt + 1}次 请求异常: {e}")
                if attempt == 0:
                    time.sleep(0.35 + random.random() * 0.35)
                    continue
                break
    raise ValueError("接口未返回播放地址 url（已尝试 rateType 回退与重试）") from last_err


def getddCalcu720p(url, pID):
    if "&puData=" not in url:
        raise ValueError("播放地址缺少 puData 参数")
    puData = url.split("&puData=", 1)[1]
    if not puData:
        raise ValueError("播放地址 puData 为空")
    if not pID or len(pID) <= 6:
        raise ValueError(f"pID 无效，无法计算 ddCalcu: {pID!r}")

    keys = "cdabyzwxkl"
    ymd = format_date_ymd()
    key_from_date = keys[int(ymd[2])]
    key_from_pid = keys[int(pID[6])]
    n = len(puData)
    ddCalcu = []
    for i in range(n // 2):
        ddCalcu.append(puData[n - i - 1])
        ddCalcu.append(puData[i])
        if i == 1:
            ddCalcu.append("v")
        elif i == 2:
            ddCalcu.append(key_from_date)
        elif i == 3:
            ddCalcu.append(key_from_pid)
        elif i == 4:
            ddCalcu.append("a")
    return f'{url}&ddCalcu={"".join(ddCalcu)}&sv=10004&ct=android'


def build_channel_entry(live, data):
    """取流并生成一条 m3u 条目；失败返回 None。"""
    name = data.get("name", "")
    try:
        respData = get_content_with_fallback(data["pID"], name)
        raw_url, url_info = _play_url_from_response(respData)
        if not raw_url:
            raise ValueError("接口未返回播放地址 url")
        real_pid = respData.get("body", {}).get("content", {}).get("contId", data["pID"])

        playurl = getddCalcu720p(raw_url, real_pid)
        rate = url_info.get("rateType", "未知")
        logo = (data.get("pics") or {}).get("highResolutionH", "")

        # tvg-id 使用直播 pID，与 epg.xml 的 channel id 对齐；tvg-name 为人可读名称
        content = (
            f'#EXTINF:-1 tvg-id="{data["pID"]}" tvg-name="{name}" '
            f'tvg-logo="{logo}" group-title="{live}",{name}\n{playurl}\n'
        )
        print(f"频道 [{name}] rateType={rate} → 更新成功")
        return content
    except Exception as e:
        print(f"频道 [{name}] 更新失败！ ERROR: {e}")
        return None


def update(live, url):
    """
    拉取某分类频道列表并顺序取流。
    返回 (m3u条目列表, 频道名->pID 映射)。
    """
    resp = _get_http_session().get(url, headers=headers, timeout=15)
    response = resp.json()
    if _http_debug_enabled():
        _emit_http_debug_block(
            f"[节目单] GET {url}  status={resp.status_code}  分类={live}",
            json.dumps(response, ensure_ascii=False, indent=2),
        )
    dataList = (response.get("body") or {}).get("dataList") or []
    entries = []
    pid_map = {}
    for data in dataList:
        pid = data.get("pID")
        if not pid or pid in PID_NOT:
            continue
        name = data.get("name") or ""
        if name:
            pid_map[name] = pid
        entry = build_channel_entry(live, data)
        if entry:
            entries.append(entry)
    return entries, pid_map


def main():
    _require_apipost_creds()

    header = (
        r'#EXTM3U x-tvg-url="https://gh-proxy.org/https://raw.githubusercontent.com/tiaotiaotiger/migu_video/refs/heads/main/epg.xml" catchup="append" catchup-source="&playbackbegin=${(b)yyyyMMddHHmmss}&playbackend=${(e)yyyyMMddHHmmss}"'
        + "\n"
    )

    all_entries = []
    channel_pid_map = {}
    for live in lives:
        print(f"\n分类 ----- [{live}] ----- 开始更新...")
        url = f'https://program-sc.miguvideo.com/live/v2/tv-data/{LIVE[live]}'
        entries, pid_map = update(live, url)
        all_entries.extend(entries)
        channel_pid_map.update(pid_map)

    writefile(path, header + "".join(all_entries))
    print("\n全部更新完成！m3u 文件已生成：", path)

    write_channels_pid_json(channels_pid_json, channel_pid_map)
    print("频道映射已写入：", channels_pid_json, "（共", len(channel_pid_map), "条）")


if __name__ == "__main__":
    main()
