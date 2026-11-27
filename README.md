# Ditto Agent Lab｜MySQL 與共同修訂測試版

聊天、來源預覽、選取修訂、貼圖、完整版本歷史及查詢回饋。仍為獨立測試系統：未串接正式 Ditto、真實登入或自動更新知識庫。

## 在現有 Ubuntu 24.04 虛擬機更新

先停止舊程式（Ctrl+C），再於原專案目錄執行：

```bash
git pull --ff-only
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

若尚未 clone：先執行 `git clone https://github.com/Dancingbear0305/AI-Agent.git` 再 `cd AI-Agent`。若缺少 venv，經該機管理規範允許後執行 `sudo apt install python3-venv`。不要使用 sudo pip。

### 設定本機 MySQL cindydb

假設已建立專用資料庫 `cindydb`、帳號 `cindy_app` 並授權；不需要更改 root 或其他人的帳號，不需要重啟 MySQL。

第一次才複製設定（已有 .env 時不要覆蓋）：

```bash
cp -n .env.example .env
chmod 600 .env
nano .env
```

填入 `DB_PASSWORD` 的真實密碼，只留在虛擬機，不要貼到 GitHub 或聊天。預設設定如下：

```dotenv
DB_BACKEND=mysql
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=cindydb
DB_USER=cindy_app
DB_PASSWORD=請在虛擬機填入你的密碼
HOST=127.0.0.1
AI_MODE=demo
```

值可以用單引號或雙引號包住；不支援變數展開、跳脫字元或行尾註解。既有環境變數優先於 .env；環境變數如有舊值，請先移除或同步更新。如果 TCP 驗證失敗，可在直接 Python 模式設定 `DB_SOCKET=/var/run/mysqld/mysqld.sock`，沿用本機 Unix socket。

確認密碼不會被 Git 追蹤：

```bash
git check-ignore -v .env
git ls-files -- .env
```

第二行應無輸出。程式會自動讀 .env；資料庫帳密不會送到前端。不要執行或分享會列出環境密碼的指令，例如未遮蔽的 `docker compose config`。

啟動：

```bash
python app.py
```

首次會在 cindydb 建立本專案資料表及虛構知識。**請使用獨立的 cindydb，不要填其他應用的資料庫；本程式使用 knowledge、queries 等通用表名。** MySQL 連線失敗會停止，不會改寫 root 或退回 SQLite。

### 打開網頁

虛擬機本身的瀏覽器開 `http://127.0.0.1:8080`。如要允許已核准的內網測試，在 .env 設定 `HOST=0.0.0.0` 並重啟，再從 Windows 瀏覽器輸入 `http://虛擬機IP:8080`；需網路及防火牆允許，不能填 0.0.0.0 作目的網址。

本版沒有真實登入，能連到服務的人都能查詢及修改。僅供限定範圍的測試；SSH 通道可保留 HOST=127.0.0.1。

## 新操作

- 回答內的來源標籤：滑鼠移上或鍵盤聚焦即在回答下方展開，推開下方內容，不覆蓋 AI 回答；點擊可固定。顯示的是回答當時的知識快照，包含附件。
- 在知識正文或來源預覽選取文字：出現「修改選取內容」；聊天內的按鈕位於該則回答下方，游標移上／鍵盤聚焦／點擊即可展開內嵌編輯區，不跳出遮罩或覆蓋回答。輸入替換文字，確認完整知識後保存；游標移開不會丟失輸入。知識庫頁仍使用原編輯視窗。
- 在 AI 回答選取：確認要更新的來源；若無法唯一對應原文，直接編輯全文預覽，不能任意把生成文字當原文替換。
- 浮框內 Ctrl+V 貼圖或選擇檔案：PNG/JPEG/WebP，每張原始檔不超過 2 MB、1600 萬像素；每次最多 4 張新圖，每篇最多 12 張。伺服器重新編碼後存進 MySQL（或 SQLite），隨知識版本關聯保存。圖片是附件，不會自動 OCR，也不會送模型解讀。
- 修改後顯示當前正文，下方列出日期、修改差異與修改人標籤，展開可看修改前後全文、原因及該版本圖片。
- 舊版內容修訂若已過期，會拒絕保存；重新開啟知識庫最新版本後再修改，不自動覆寫他人的修改。
- 「總查詢／回饋／知識修訂」三個數字卡片可點擊，切換相應紀錄；已移除提問人數。知識修訂不含系統初始資料，新建知識計為一筆。
- 回饋「太冗長」只記錄，不會偷偷改 prompt。模型模式提供「重新精簡回答」，以原問題及原來源重新產生一則精簡版，原回答仍保留，紀錄顯示關聯。

## 模型設定

demo 不需 key，顯示檢索原文，不會摘要。MySQL 與 AI 是兩個獨立設定。

如要真正生成回答，在 .env 設定 `AI_MODE=openai`、`AI_BASE_URL`（以 /v1 結尾）、`AI_MODEL` 及 `AI_API_KEY`，重啟。適用相容 Chat Completions 的公司核准服務或本機模型。key 不會提交或送到前端。

簡單關鍵字檢索不是語意搜尋；對話為逐題查詢，沒有前文推理。模型來源需人工核實，修改 prompt 為手動版本管理，回饋不是模型訓練。

## 舊資料與備份

既有 SQLite `data/ditto.sqlite3` 不會被刪除；換 MySQL **不會自動搬移舊資料**，MySQL 初次使用獨立測試資料。若要沿用 SQLite，在 .env 設 `DB_BACKEND=sqlite`。正式資料搬移應另行核對與備份。

MySQL 的文字、圖片、查詢與版本都在資料庫，請交由該機既有備份流程備份 cindydb；備份不要放 Git。`.gitignore` 已排除 .env、venv、資料目錄、SQL 備份、常見金鑰及日誌，但仍需檢查實際提交內容。

## Docker（Linux 選用）

也可以用 `docker compose up -d --build`。本版改為 **host network**，讓容器連到虛擬機本機 MySQL，因此僅適用 Linux，不需對外開放 3306。Compose 讀 .env 並傳入設定。HOST 決定網頁監聽範圍；Docker 使用 TCP DB_HOST/DB_PORT，不使用 DB_SOCKET。

原本 Docker SQLite named volume 仍保留；`docker compose down` 不刪資料，勿用 `down -v`。SQLite 直接 Python 與 Docker 的資料目錄不同。

## 驗證

```bash
source .venv/bin/activate
python -m unittest -v
```

測試預設使用暫存 SQLite，不讀寫 MySQL 資料（測試檔會強制隔離）；詳細手動案例見 TESTING.md。JavaScript 語法可用 `node --check static/app.js` 檢查。

## 批量匯入、分類及搜尋（新增）

更新時需重新在 venv 執行 `pip install -r requirements.txt`，新增 pypdf 與 python-docx。程式啟動會建立附加資料表，保留舊知識、查詢與歷史；舊知識預設「未分類」。資料庫變更前先依既有流程備份 cindydb，不需要重裝 MySQL。

- 共同知識庫現在一列一篇，顯示總篇數與搜尋符合數。先顯示摘要，展開時才載入全文、圖片、原檔下載及修訂歷史。
- 新增／修改／批量匯入都能選分類，可新增分類。分類隨版本保存；一篇一個主分類，關鍵字欄位仍可使用多個標籤。
- 搜尋支援標題、關鍵字、正文的部分文字與多詞 AND，忽略英文大小寫；停止輸入 300ms 才查詢。每頁 20 篇，舊請求結果不覆蓋新結果。不是錯字容錯或語意搜尋。
- 搜尋使用 MySQL／SQLite 的 substring LIKE，包含 `%keyword%`，仍可能掃描正文；尚未以大量真實資料做壓測。前端不載入所有正文或歷史。大量知識應再評估中文 ngram 全文索引或搜尋服務。
- 批量匯入每批最多 20 檔，逐檔解析、預覽並確認，可改標題、正文及分類；部分失敗不影響已成功項目，可單獨重試。上傳解析與確認匯入期間，請等候完成再繼續操作。
- 文字 PDF、DOCX、UTF-8 TXT／MD：每檔最多 8 MB、解析後最多 10 萬字元；PDF 最多 200 頁，不接受加密 PDF。DOCX 擷取段落與表格文字，不保留排版或內嵌圖片；PDF 不擷取內嵌圖片及排版。
- PNG／JPG／WebP：沿用圖片 2 MB 與像素限制。獨立圖片能作為知識附件匯入，但需在預覽填寫可查詢的說明，沒有自動 OCR。掃描 PDF 沒有文字時會提示先做 OCR，不把空內容當成解析成功。
- 每檔原始內容、匯入人、時間與 SHA-256 留存於資料庫。相同內容不重複建立知識；每檔知識建立、原檔關聯與分類在同一交易提交。未確認的預覽超過 7 天，會在後續預覽時清除。

## 嵌入模式與懸浮機器人（測試整合）

啟動後開啟 `/demo`，例如 `http://虛擬機IP:8080/demo`。示範殼模擬外部導航與業務頁面，**不是正式 Ditto**。可切到「其他業務頁面」，直接開機器人查詢。

- `/?mode=embed&theme=dark`：隱藏獨立側欄、使用橫向功能頁籤，供外層網站嵌入。
- `/?mode=compact&theme=dark`：精簡聊天模式，供懸浮問答使用。
- 機器人與問答框可拖曳，右下角可調整問答框大小，也支援方向鍵調整。具備收合、關閉及頁面固定入口重新開啟；問答框大小與開啟狀態存在 localStorage；每次開啟、收合、重新顯示與視窗縮放都回到右下角，拖曳位置只在本次狀態有效。
- 問答使用相同 API、知識與紀錄。最近 30 筆對話與測試身分保存在同分頁 sessionStorage，同來源的完整頁／懸浮 iframe 會同步；換分頁不保證同步，完整歷史仍在伺服器紀錄頁。瀏覽器儲存空間有限，失敗時會提示。

正式 Ditto 建議由維護者設定**同來源反向代理**（例如 `/agent/`），並接真實登入／權限。本服務的 frame-ancestors 只允許同來源；沒有為任意外部網站開放 CORS 或 iframe。

同來源掛載後，可以在 Ditto 的內容區放：

```html
<iframe src="/agent/?mode=embed&theme=dark" title="Ditto AI Agent"></iframe>
```

在全站共用版型底部載入機器人（網站 CSP 必須允許對應 script、style 及 frame）：

```html
<script defer src="/agent/widget.js" data-theme="dark"></script>
<button onclick="DittoAgent.open()">開啟問答</button>
```

上述按鈕只是整合示意；嚴格 CSP 的網站應用既有外部 JavaScript 綁定 click，像 demo.js 一樣。可呼叫 `DittoAgent.open()` 開啟問答、`show()` 顯示收合機器人、`reset()` 恢復可見位置。機器人使用 Shadow DOM 隔離樣式，不會自動讀取宿主頁內容。

反向代理 `/agent/` 必須保留尾端斜線，並剝除前綴後送進此服務；相對 API／資源網址因此能保留前綴。上傳上限與讀取逾時要由部署者配合調整（本服務 JSON 請求上限 12 MB）。不應直接在正式公開頁面掛上目前沒有登入保護的測試服務。

## 新版檢查

Python：`python -m unittest -v`（23 項，預設只使用暫存 SQLite）。
可選的 DOM 互動檢查：Node.js 24.15+（或 package.json 所列支援版本），執行 `npm install` 後 `npm test`。不影響 Python 啟動；不用 npm 也能使用網站。

## Ditto 外觀模擬頁更新

`/demo` 現在依使用者截圖重建外層版型：藍灰主選單、工具箱次選單、深色頂部列、備站標籤、模擬開關、麵包屑及右側工作區。主側欄的 AI Agent 群組可切換實際 AI 問答、共同知識庫、批量匯入、查詢與回饋、Prompt 管理；iframe 保留在頁面中，不因切換功能而重新建立。

- 其他業務入口使用明確標示的虛構資料，僅展示將來嵌入後的感覺。頂部開關只改本機展示狀態，不呼叫任何正式 API。
- 使用新繪製的圖示、模擬帳號與 DEMO 浮水印，不含公司原始碼檔案、內部網址、真實聯絡資訊或正式站台控制。沒有外部 CDN 依賴。
- 完整問答、知識庫等仍操作測試版資料庫，並非全頁純假畫面。懸浮機器人可在業務示範頁使用；右上角可重新顯示或開啟。
- `shell=ditto` 會套用嵌入式深色表面、隱藏重複導航；父子頁以相同來源且檢查來源視窗的 postMessage 切換頁面。這是模擬整合協定，不是正式 Ditto 登入整合。
- 更新後重新啟動 `python3 app.py`，打開原網址後加 `/demo`，瀏覽器 Ctrl+Shift+R。`.env`、資料庫與 Python 套件不需調整。
- `npm test` 增加模擬殼測試：雙側欄、工具搜尋、頁面切換、模擬開關、機器人入口及同來源訊息驗證。這次無法操作真實瀏覽器，尚未完成視覺像素與手機操作驗收。

## 主側欄與機器人定位更新

- `/demo` 的「AI Agent」已是主選單的一級群組，五個子項直接列在主側欄：AI 問答、共同知識庫、批量匯入、查詢與回饋、Prompt 管理。預設進入 AI 問答。
- AI 功能不再放在工具箱。進入 AI Agent 時隱藏工具箱次側欄，右側內容區使用完整寬度；工具箱仍保留其他展示工具。
- 懸浮機器人每次開啟、收合、關閉後重新顯示及重新整理，都定位到視窗右下角。舊版保存的座標不再用來決定初始位置，不需手動清 localStorage。
- 仍可手動拖曳；下次切換開啟／收合狀態時回到右下角。問答框大小保留，窄視窗會限制位置與尺寸。
- 修正拖曳對話框後收合，下一次點機器人可能被當成拖曳殘留點擊而忽略的問題。
- 本次只改前端，無資料庫或套件變更。
