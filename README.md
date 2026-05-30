# apple-books-highlights

在 Mac 上读取 [Apple 图书](https://www.apple.com/apple-books/) 的高亮与笔记，通过本地 Web 界面浏览、复制和导出 Markdown。

所有数据仅在本地读取，不上传任何服务器。

## 功能

- 从 Apple Books 本地数据库读取高亮（无需手动复制）
- Web 界面：按书浏览、搜索、单条/批量复制
- 导出 Markdown 文件
- （可选）命令行同步到 Microsoft OneNote

## 隐私说明

- 本工具只读取你电脑上的 Apple Books 数据库文件
- 不会收集、上传或存储你的读书笔记到第三方
- 请勿将 `config.json`、`token_cache.json` 提交到 Git

## 前置条件

### 完全磁盘访问权限

脚本需要读取：

`~/Library/Containers/com.apple.iBooksX/Data/Documents/`

请在 **系统设置 → 隐私与安全性 → 完全磁盘访问权限** 中，勾选你使用的终端（Terminal / iTerm / Cursor）。

### （可选）OneNote 同步

需要 Microsoft Azure 应用注册，详见下方「可选：OneNote 同步」。

## 安装

```bash
git clone https://github.com/YOUR_USERNAME/apple-books-highlights.git
cd apple-books-highlights

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 使用

### Web 界面（推荐）

```bash
python ui.py
```

浏览器会打开 http://127.0.0.1:8765

- 浏览所有书和高亮
- 搜索书名、作者、高亮内容
- **复制** / **复制全部**
- **导出** Markdown

### 命令行

```bash
# 列出有高亮的书
python sync.py list

# 导出 Markdown
python sync.py export --output ~/BooksExports

# （可选）同步到 OneNote
python sync.py sync --dry-run
python sync.py sync --book <asset_id>
```

`asset_id` 来自 `list` 命令输出。

## 可选：OneNote 同步

1. 打开 [Azure 应用注册](https://portal.azure.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade)
2. 新建注册 → 账户类型选「任何组织目录中的账户和个人 Microsoft 帐户」
3. 添加 Microsoft Graph 委托权限：`Notes.Create`、`Notes.ReadWrite`、`User.Read`
4. 身份验证 → 允许公共客户端流：**是**
5. 复制 **应用程序(客户端) ID**

```bash
mkdir -p ~/.apple-books-highlights
cp config.example.json ~/.apple-books-highlights/config.json
# 编辑 config.json，填入 client_id
```

若你曾使用旧版目录 `~/.books-to-onenote/`，可将其中 `config.json` 复制到新目录。

## 本地文件

| 路径 | 说明 |
|------|------|
| `~/.apple-books-highlights/config.json` | OneNote 配置（可选） |
| `~/.apple-books-highlights/sync_state.json` | 同步状态（可选） |
| `~/.apple-books-highlights/token_cache.json` | Microsoft 登录缓存（可选） |

## 故障排查

**找不到数据库** — 确认已安装「图书」且至少有一条高亮。

**Permission denied** — 开启「完全磁盘访问权限」。

**导出 500 错误** — 重启 `python ui.py` 确保使用最新代码。

## 许可证

[MIT](LICENSE)
