# 发布到 astm32 网页（增量更新规则）

站点：`http://114.132.102.121:8000/astm32/`（HTTP Basic 认证，用户名密码在服务器
`/home/ubuntu/ai-daily/.auth`，只在服务器本机读取，不要写进仓库或日志）。

服务器：腾讯云 Lighthouse，`ubuntu@114.132.102.121`，密钥
`B:\whale-girl\memory\private\ssh\whale_ed25519`。
站点根目录：`/home/ubuntu/ai-daily/site/astm32/`，由 `~/ai-daily/serve.py 8000` 提供服务。

## 1. 目录与格式（不要改）

```text
site/astm32/
├── index.html        # 阅读器（改前端才动它）
├── index.json        # 全库索引：[{i,t,p,d,s,n,x}]
├── imgmap.json       # {"D:\\Astm32\\…\\x.png": {src,out,size}}
├── notes/<i>.md      # 源笔记去掉 YAML frontmatter 后的原文（逐字，不转 HTML）
├── img/<name>.webp   # 图片按 basename 扁平存放，q=80
└── katex/            # 公式渲染
```

`index.json` 字段：

| 字段 | 含义 |
|---|---|
| `i` | 四位序号，对应 `notes/<i>.md`；只增不改，新增从 max+1 起 |
| `t` | 第一个 `# ` 标题 |
| `p` | vault 内相对路径（`/` 分隔） |
| `d` | `p` 的第一段（课程目录），根文件为空 |
| `s` | `p` 的第二段（章节目录） |
| `n` | 源文件字符数（含 frontmatter） |
| `x` | 去 Markdown 后的摘要（约 120 字） |

阅读器解析图片的两条规则（改 index.html 时不能破）：

1. `<img src="…">`：取 basename、去扩展名，换成 `img/<name>.webp`；
2. `![](path)`：**必须做同样的映射**，否则会去请求 `assets/…` 导致 404；
   先 `decodeURIComponent` 再 `encodeURIComponent`，避免中文名二次转义。

## 2. 增量更新流程

1. **拉线上状态**（用来比对，不动站点）

   ```bash
   site=/home/ubuntu/ai-daily/site/astm32
   ssh … "cat $site/index.json"      > index.json
   ssh … "cat $site/imgmap.json"     > imgmap.json
   ssh … "cd $site/notes && md5sum *.md" > notes_md5.txt
   ssh … "cd $site/img   && md5sum *.webp" > img_md5.txt
   ```

2. **本地生成增量**（脚本 `scripts/site_export.py`）

   ```bash
   python scripts/site_export.py --vault D:/Astm32 --state <上一步目录> --stage <staging>
   ```

   规则：

   - 笔记：`md5(去 frontmatter 的正文)` 与 `notes_md5.txt` 不同才写；新路径追加索引，
     `i = max(i)+1`；同时重算 `t/d/s/n/x`（曾因只更新 n/x，把占位期的「待补充」标题留在线上）。
   - 图片：源文件大小与 `imgmap.size` 相同就跳过（避免整批重编码）；只对变更/新增的图
     转 webp 并加入 `imgmap`。
   - 输出 `stage/{notes,img}/`、`stage/index.json`、`stage/imgmap.json` 和上传清单。

3. **上传**（先备份）

   ```bash
   ssh … "cd $site && cp index.json index.json.bak-$(date +%Y%m%d-%H%M) && cp imgmap.json imgmap.json.bak-…"
   tar cf - -C stage . | ssh … "tar xf - -C $site"
   ```

   `index.html` 单独 `scp` 并保留 `.bak-*`；不要用 tar 把整个目录覆盖，页面可能正在被看。

4. **验收**（必须做）

   ```bash
   ssh … "cd $site && ls notes | wc -l; ls img | wc -l; \
     python3 -c 'import json;print(len(json.load(open(\"index.json\"))))'"
   # 带 cookie 取图 200、不带凭证 401
   ```

   再抽一张刚改的图，本地与线上 `md5sum` 对比；抽一篇新笔记 `head` 看正文。

## 3. 两个已经踩过的坑

### 3.1 图片 401（手机端）

现象：页面能打开，图片全是破图；日志里 `GET /astm32/img/… 401`。
原因：`<img>` 子请求没有携带 Basic 认证头（移动端更常见）。
修法：`serve.py` 在 Basic 认证通过时下发 cookie，并在 `_check` 里同时认 cookie：

```python
COOKIE = 'astm32=' + base64.b64encode(CRED.encode()).decode() if CRED else ''
# _check:
if got == TOKEN:
    self._bless = True
    return True
if CRED:
    want = base64.b64encode(CRED.encode()).decode()
    for part in self.headers.get('Cookie', '').split(';'):
        k, _, v = part.strip().partition('=')
        if k == 'astm32' and v == want:
            return True
# end_headers:
if getattr(self, '_bless', False):
    self.send_header('Set-Cookie', COOKIE + '; Path=/; Max-Age=2592000; SameSite=Lax')
    self._bless = False
```

改完 `python3 -m py_compile serve.py`，再重启：

```bash
cd /home/ubuntu/ai-daily && setsid nohup python3 serve.py 8000 >> serve.log 2>&1 < /dev/null &
```

注意：ssh 里起后台进程时要 `< /dev/null` 并 `setsid`，否则 ssh 会话会挂住。

### 3.2 Markdown 图片 404

现象：新笔记/ESP32 笔记的图不显示，日志是 `GET /astm32/assets/… 404`。
原因：阅读器只给 `<img>` 做了 `img/<name>.webp` 映射，`![]()` 原样输出。
修法：在 `inline()` 的 `![]()` 分支里做同样的映射（保留 http/data 外链）。
改前 `node --check` 抽出的 `<script>` 做语法校验。

## 4. 回退

线上保留 `index.json.bak-*`、`imgmap.json.bak-*`、`index.html.bak-*`、`serve.py.bak-*`。
回退就是把对应 `.bak-*` 覆盖回去并重启服务（`serve.py` 改动才需要重启）。

## 5. 每次更新后要报的数字

- `notes` 文件数、`index.json` 条目数、`img` 文件数；
- 本次新增/更新笔记数、上传图片数；
- 抽检：1 张图 md5 一致 + 1 篇新笔记正文正确。

## 6. 加密视频页（`/video`，独立口令）

站点里另有一条视频线，和笔记站互不影响：

- 路径：`/video/`；口令文件 `~/ai-daily/.auth-video`（`用户名:密码`，权限 600）。
- `serve.py` 按路径分流：`/video*` 用 `.auth-video`，其余用 `.auth`；
  cookie 名也分开（`vid` / `astm32`），两套口令**不能互相顶用**。
- 页面：`site/video/index.html`（播放器 + 下载按钮 + 断点记忆）。
- 大文件必须支持 **Range**（206）：播放器拖进度、手机 Safari 播放、下载断点续传都依赖它。
  实现要点：`bytes=start-end` / `bytes=start-` / `bytes=-suffix` 三种写法，越界回 416，
  且 `copyfile` 必须分块写（否则 500MB 视频会被整个读进内存）。

上传与验收：

```bash
scp video.mp4 ubuntu@host:~/ai-daily/site/video/xxx.mp4.part
ssh … "cd ~/ai-daily/site/video && mv xxx.mp4.part xxx.mp4 && md5sum xxx.mp4"
# 本地 md5 必须一致；再验：
#   HEAD → Content-Type: video/mp4、Accept-Ranges: bytes
#   Range 0-1023 → 206 + Content-Range
#   不带凭证 → 401
```

重启只走 `bash ~/ai-daily/start.sh 8000`（脚本里用 pid 文件，避免 `pkill -f serve.py`
把 ssh 自身一起匹配掉——这个坑已经踩过）。
