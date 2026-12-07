# Dashboard 資料交接需求（交給 Analysis 組與其 AI）

請根據已清理、已驗證的正式資料，交付可接入 Dashboard 的 **Requests 表**與 **Notes 表**、欄位字典、指標定義和全量核對報告。這份文件是資料契約；欄位名稱可依實際程式調整，但交付時須提供一對一對照。不要填示意數字，不要把目前的互動原型當成正式分析結果。

## 0. 已確定的分析範圍

- Dashboard 有兩個獨立分頁：Requests 分析 Coverage；Notes 比較已有明確 Topic 的 Notes。兩頁可使用不同來源、截止時間與分母，各自標明。
- Requests 以 **貼文／`tweetId` 在選定 Feed 的資格事件**為單位；同一貼文在同一 Feed 只計一次，不同 Feed 可能重疊。包含沒有 Note 的合格貼文。
- Notes 以 **一則 Note／`noteId` 一列**。只把最終 Topic mapping 中 `topic_status = classified` 且具有明確 Topic 的 Notes 放進比較表；未分類等群組保留在範圍核對報告。不要假設永遠是九或十個 Topic，以最終核准版本的標籤清單為準。
- 日期篩選選擇 cohort：Requests 用該 Feed 的 eligibility 時間；Notes 用 Note 建立時間。七天 observation window 是每一筆進入 cohort 後可觀察的時間，不等於畫面上的日期範圍。
- `HELPFUL` 等 Rating 類別與首次非 `NEEDS_MORE_RATINGS` 的系統 Status 是兩種不同欄位。Time to first status 不能寫成 Time to publication。

## 1. 交付物與檔案格式

| 交付物 | 粒度／格式 | 用途 |
|---|---|---|
| `requests_dashboard.parquet` | 每個 `tweetId` × `feed` 一列；如同一 Feed 有多次資格事件，先記錄並說明採用哪次 | 任意日期、Feed、週次、每日切換後重算 Coverage |
| `notes_dashboard.parquet` | 每個已分類 `noteId` 一列 | 任意建立日期與 Topic 單選／多選後重算 Notes 指標 |
| `dashboard_metric_definitions.md` | 文字 | 每個欄位和指標的來源、公式、單位、時間邊界、缺失處理 |
| `dashboard_validation.md` | 表格與文字 | 全量來源、列數、排除原因、Join 關係、對帳、未決事項 |
| `topic_summary.csv` | 每個 Topic 一列 | 與動態 Dashboard 計算互相核對；不是唯一資料輸出 |
| `requests_weekly_check.csv` | 每 Feed × 每個 UTC 日曆週一列 | 與 Dashboard 每週 Coverage 圖互相核對 |

請同時回報每份檔案的**本機絕對路徑、資料版本、產出時間、資料截止時間、列數與欄位清單**。完整資料留在本機，不提交 Git；不要把原始資料複製進專題或上傳到外部服務。若需分享程式，將程式與資料分開。

## 2. Requests 表：必要欄位

欄位以建議的 Dashboard 名稱列示。保留來源欄位名稱對照；ID 一律用字串，時間一律標明 UTC。

| 欄位 | 型態 | 必要定義與來源 |
|---|---|---|
| `tweet_id` | string | 來源 `tweetId`；每 Feed 唯一貼文鍵。不得轉浮點數。 |
| `feed` | category | `Standard`、`Small`、`Large`、`XL`。分別對應 `noteRequestFeedEligibleAtMillis`、`apiSmallFeedEligibleAtMillis`、`apiLargeFeedEligibleAtMillis`、`apiXlFeedEligibleAtMillis`。 |
| `eligible_at_utc` | timestamp | 該 Feed 正值、可解析的資格時間；原欄位單位為 epoch milliseconds。這是資格事件，不宣稱是使用者點擊 Request 的時間。 |
| `eligibility_date_utc` | date | 從 `eligible_at_utc` 衍生，供每日圖。 |
| `eligibility_week_utc` | date | 該日期所在的週一，週區間為週一 00:00 UTC 至下週一 00:00 UTC。 |
| `snapshot_cutoff_utc` | timestamp | 這份 Requests 與匹配 Notes 可被觀察到的資料截止時間；來源與時區須查證。 |
| `observation_window_days` | integer | 預設 7。若 Dashboard 允許改觀察窗，需提供可重算的事件時間及明確支援範圍。 |
| `has_complete_7d_followup` | boolean | `eligible_at_utc + 7 days <= snapshot_cutoff_utc`。未成熟貼文不可當作「沒有 Note」。 |
| `first_qualifying_note_id` | string nullable | 該貼文在 eligibility 後七天內最早的一則符合條件 Note；同時出現時定義 tie-break。沒有觀察到時為 NULL。 |
| `first_qualifying_note_at_utc` | timestamp nullable | 對應 Note 建立時間，須在 eligibility 到 eligibility + 7 天內且不晚於 cutoff。 |
| `covered_within_7d` | boolean nullable | 成熟 cohort 中有至少一則合格新 Note 為 true，沒有為 false；未成熟為 NULL。 |
| `hours_to_first_note` | number nullable | `first_qualifying_note_at_utc - eligible_at_utc`，只在 covered 時有值，單位小時。可選展示，但須用來核對匹配。 |

原始清理資料中無效或非正值的 Feed eligibility、重複 `tweetId`、沒有可用 Note 時間、Note 在 eligibility 之前／七天之後／cutoff 之後等，請逐類計數並說明。若資料實際不能形成上述唯一鍵，不要任意去重，先提供重複鍵與處理規則。

### Requests 頁圖表及計算

1. **總覽卡**：選定日期與 Feed 中，成熟的 `eligible_posts`、`covered_posts`、`no_qualifying_note_posts`；`coverage_rate = covered_posts / eligible_posts`。分母為零顯示 N/A。最新週未滿七個日曆日和 cohort 尚未成熟是兩種不同情況，分開顯示。
2. **每週 Coverage 折線**：預設資料截止日所在的 UTC 日曆週和前三週，或明確說明為何改採其他四週。每週先加總成熟貼文分子、分母，再計算比例；不得平均每日比例。標真實日期區間；最後一週可能只含部分日期。
3. **點選週次後的每日折線**：顯示被選那週週一至週日的七個位置，每天的成熟貼文數、covered 數、rate；超出日期篩選範圍留空。無成熟分母顯示 N/A。
4. **Feed 比較**：各 Feed 獨立計算。相同 `tweet_id` 可出現在不同 Feed，不可把四個 Feed 的列數直接相加成不重複 Overall。若交付 Overall，另外提供明確的跨 Feed 去重與資格時間規則。

## 3. Notes 表：必要欄位

請以最終核准的 `notes_integrated.parquet` 為主表，與最終核准的 Topic mapping 依**字串 `noteId`** 一對一匹配。先驗證兩表 ID 唯一性。`classification` 是原本的 Note 類型，不能當作新 Topic。以下是交付表所需欄位，現有整合檔對應名稱列在最後一欄。

| 欄位 | 型態 | 定義／現有來源 |
|---|---|---|
| `note_id` | string | `noteId`；唯一、非空。 |
| `note_created_at_utc` | timestamp | `createdAt`；依既定清理規則解讀時區。 |
| `topic` | category | 最終 mapping 的 `topic`，只保留明確分類。 |
| `topic_status` | category | 必須是 `classified`；供驗收。 |
| `topic_mapping_version` | string | Mapping 版本；若最終版本欄名不同，提供對照。 |
| `language` | string nullable | 現有 Notes `lang`；展示分類涵蓋的語言，不因缺值推測語言。 |
| `ratings_observed` | boolean | 是否有來源 Rating 匯總匹配；現有 `ratings_observed`。 |
| `usable_rating_count` | integer | 現有 `rating_count`；快照內可用 Rating 筆數。沒有匹配時可為觀察到的 0，須另保留 match flag。 |
| `helpful_count` | integer | 現有 `helpful_count`。 |
| `somewhat_helpful_count` | integer | 現有 `somewhat_helpful_count`。 |
| `not_helpful_count` | integer | 現有 `not_helpful_count`。 |
| `valid_helpfulness_count` | integer | 三種已識別 Rating 類別之和。 |
| `missing_helpfulness_count` | integer | Rating 存在但類別空白的數量。 |
| `unknown_helpfulness_count` | integer | Rating 類別不在已識別三類的數量。 |
| `status_observed` | boolean | 現有 `status_observed`；表示 Status 表匹配，不代表已取得首次狀態。 |
| `status_creation_time_matches` | boolean nullable | 現有同名欄位；檢查 Status 與 Notes 建立時間一致。 |
| `first_non_nmr_status` | string nullable | `status_firstNonNMRStatus`；首次離開 Needs More Ratings 的系統狀態。不要改用 current status。 |
| `first_non_nmr_at_utc` | timestamp nullable | `status_timestampMillisOfFirstNonNMRStatus_utc`；來源數字欄為 epoch milliseconds。 |
| `status_history_usable` | boolean | 依既定 Status 品質規則衍生；須說明 matched、時間一致、標籤及事件時間有效的判準。 |
| `has_complete_7d_followup` | boolean | Note 建立後滿七天且不晚於確認過的 Status cutoff。 |
| `first_status_within_7d` | boolean nullable | 對可用 Status history、完整追蹤的 Notes，首次有效非 NMR 狀態是否在七天內；不適用或無法判定為 NULL，不能假設 false。 |
| `hours_to_first_status` | number nullable | 有效首次非 NMR 時間減 Note 建立時間，單位小時；不合理或無法確認則 NULL 並計數。 |
| `snapshot_cutoff_utc` | timestamp | Notes、Ratings、Status 的各自截止時間如不同，請分別提供，勿默認相同。 |

若任何欄位在正式來源中無法可靠產出，請保留空值或標記為未提供，說明阻礙，不要自行填補。上述全量 Rating 彙總是**快照累積數**；若要分析「首日 Rating」或固定七天 Rating 活動，須回到逐筆 Rating 事件及時間戳另算，不得由累積筆數或最早／最晚時間推導。

### Notes 頁圖表及計算

| 圖／表 | 交付計算 | 分母、篩選與顯示 |
|---|---|---|
| Topic 分布 | 每 Topic 不重複 Note 數及佔已分類 Notes 比例 | 日期先篩 `note_created_at_utc`；無 Topic 選擇時顯示全部明確 Topic。 |
| Rating 覆蓋 | 每 Topic 有至少一筆可用 Rating 的 Notes 數、無可用 Rating 的 Notes 數及比例 | 分母是該 Topic 所有 Notes；區分「無來源匹配」與「有來源但無可用 Rating」。 |
| Rating 類別分布 | 每 Topic 各類 Rating 數與 pooled `helpful_share` | `SUM(helpful_count) / SUM(valid_helpfulness_count)`；同時顯示三類計數、有效 Rating 總數及有有效 Rating 的 Note 數。分母為零 N/A。 |
| 七天首次狀態完成率 | 七天內首次取得有效 Helpful／Not Helpful Status 的 Note 數與比例 | 分母僅含完整七天追蹤、Status history 可判定的 Notes；缺匹配與無法判定另列。不可把缺史當作未完成。 |
| 首次狀態時間 | 七天內完成者的 `hours_to_first_status` 中位數、完成者數；可加 P25/P75 | 只用符合上述完成條件者。未完成者不能填零；不要平均 Topic 中位數。 |
| Topic 比較表 | 上述五組數字、各自分母、缺值／不適用數 | 可排序；單選 Topic 顯示同日期、全部已分類 Notes 的 benchmark；多選只顯示選中的 Topic，重新以底層列計算。 |

Topic 多選時，不得平均各 Topic 的比例或中位數。所有比例由篩後分子、分母重新計算；中位數由篩後的 Note 事件時間重新計算。單選 Topic 的基準使用**相同建立日期範圍、全部明確分類 Topic**，不受該 Topic 選擇影響。若語言或 Note 類型篩選最終加入，需明定是否也套用於基準。

## 4. 全量驗證與可讀的 Data Scope

請提供以下實際數字、計算程式位置與證據，不只檢查樣本：

1. Requests：來源版本、列數、不重複 `tweetId` 數、每 Feed 有效資格數、無效／非正值／重複鍵數、成熟／未成熟數、covered／未 covered 數；逐週及逐日總數對帳。覆蓋匹配使用的 Notes 來源是否完整，若只有部分 shard，明確寫在圖表旁的限制。
2. Notes：整合表 Notes 數、Topic mapping Notes 數、匹配／未匹配數、`classified` 數與比例、每個未進 Topic 比較的 `topic_status` 數和原因、各 Topic 數量加總。
3. 已分類 Notes 內：有／無來源 Rating、有／無可用 Rating、有／無有效類別 Rating、有／無 Status 匹配、Status history 可／不可判定、完整／未完整七天追蹤、七天內完成／未完成數。這些旗標可能重疊，不可任意加總成互斥類別。
4. Rating 對帳（逐 Note 與全表）：`valid_helpfulness_count = helpful_count + somewhat_helpful_count + not_helpful_count`；`rating_count = valid_helpfulness_count + missing_helpfulness_count + unknown_helpfulness_count`；若保留來源計數，`source_rating_count = rating_count + excluded_rating_count`。
5. 時間檢查：來源 epoch milliseconds 與輸出 UTC／小時轉換、負值、早於建立時間的事件、晚於 cutoff 的事件、七天邊界、時區與最新不完整日曆週。記錄各原因及筆數，不要悄悄丟列。
6. 表關係：一則 Note 可有多筆 Ratings，應先匯總至 Note；一篇貼文可有多則 Notes，Requests Coverage 只問是否至少一則符合資格。檢查 Join 前後列數、重複 ID、未匹配記錄，防止意外膨脹。
7. 每張圖提供人能讀懂的範圍文字：來源及截止日、觀察窗、分析單位、分子、分母、未納入的資料與原因。無資料時顯示 N/A 及原因，不顯示原始 JSON。

## 5. 請 Analysis 組的 AI 最後回覆

請逐項標註 **完成／無法完成／待確認**，並附交付檔路徑。特別標出：最終 Requests 版本與截止時間；是否使用完整 Notes 作 Coverage 匹配；最終 Topic mapping 版本與 Topic 數；Status cutoff 與七天追蹤可判定規則；Rating 是快照累積或固定窗。不要自行發明缺少的來源或改變既定清理規則。這些未決事項在正式 Dashboard 上線前須由組員確認。

## 參照的現有工作

- `phase2-euan/COVERAGE_HANDOFF.md` 與 `phase2-euan/coverage_analysis.py`：目前 Coverage 的單位、Feed 欄位、七天窗口及部分資料限制。
- `data/dashboard_handoff/Notes_Join-20261204T195049Z-1-001.zip` 內 `Notes_Join/JOIN_LOGIC_AND_ANALYSIS_GUIDE.md`、`RESULTS.md`：Notes、Ratings、Status 的整合欄位與核對規則。
- `data/dashboard_handoff/Topic Classification/README.md`、`topic_definitions.md`：Topic mapping 與 `topic_status`。
- `docs/dashboard-design.zh-TW.md`、`docs/dashboard-prototype.html`：畫面、篩選、週次與 Topic 互動。原型的數字是示意值。
