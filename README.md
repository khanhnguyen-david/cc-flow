# cc/flow — Visual tracker cho Claude Code skills & agents

Xem realtime, dưới dạng workflow, mỗi prompt gửi cho Claude Code đã dùng **skill**, **agent (subagent)**, **MCP tool** và tool thường nào, cùng với trạng thái của từng bước.

![Tổng quan cc/flow: thống kê, projects, workflow graph, tài khoản và quota](docs/screenshots/overview.png)

## Giao diện

> Toàn bộ ảnh chụp từ chế độ demo (`http://127.0.0.1:7777/?demo`) với dữ liệu mẫu.

### Workflow graph
Orchestrator, skill, agent và MCP server được nối theo thứ tự gọi. Tool thường được tính vào *observed activities* của node cha. Nút **Phóng to** mở graph toàn màn hình.

![Workflow graph toàn màn hình](docs/screenshots/graph-fullscreen.png)

### Timeline
Luồng dọc chi tiết từng bước: các agent chạy song song được xếp thành lane riêng, các tool thường gộp thành cụm.

![Workflow timeline](docs/screenshots/timeline.png)

### Ra chiến trường
Gửi prompt tới Claude Code ngay trên UI, chọn chiến thuật (mức quyền), rồi xem **Tình báo viên trả lời** stream về.

![Ra chiến trường và Tình báo viên trả lời](docs/screenshots/ra-chien-truong.png)

### Phòng tác chiến (ý tưởng → PRD → duyệt → thực thi)
Nơi thảo luận những chiến lược xạo lìn nhất quả đất. Hội đồng 4 vai đọc codebase rồi soạn Phương án tác chiến (PRD). Bạn duyệt từng phần trước khi giao cho Claude làm.

| Hội đồng họp | Duyệt từng phần |
|---|---|
| ![Phòng tác chiến: hội đồng đang họp và đọc codebase](docs/screenshots/phong-tac-chien-hop.png) | ![Phòng tác chiến: duyệt, sửa, bàn lại từng phần của phương án](docs/screenshots/phong-tac-chien-duyet.png) |

### Kho mìn (skills, agents, MCP)
Xem toàn bộ skill, agent, MCP server và plugin đang có, kèm scope của từng cái. Đặt mìn (cài) và Gỡ mìn (gỡ) ngay trên UI.

| Skills | MCP: scope và thứ tự ưu tiên |
|---|---|
| ![Kho mìn: danh sách skills theo scope](docs/screenshots/kho-min.png) | ![Kho mìn: MCP server, bản bị đè được làm mờ](docs/screenshots/kho-min-mcp.png) |

### Projects và session
Gom session theo thư mục project, lọc theo project, và chuyển session bằng dropdown.

![Projects và dropdown session](docs/screenshots/projects-sessions.png)

### Vibe clock, tài khoản và quota

| Vibe clock | Tài khoản & quota |
|---|---|
| ![Vibe clock: giờ bắt đầu, tổng giờ làm, chuỗi liên tục](docs/screenshots/vibe-clock.png) | ![Tài khoản và quota Mana đang dứt, Nhớt tuần này](docs/screenshots/account-quota.png) |

### Mobile

<img src="docs/screenshots/mobile.png" alt="cc/flow trên điện thoại" width="320">

```
Claude Code ──(HTTP hooks)──▶ server.py ──(SSE)──▶ ui/index.html
   PreToolUse / PostToolUse        lưu events.jsonl      workflow + stats
   SubagentStart / Stop …          127.0.0.1:7777
```

Không cần cài gì: chỉ dùng Python 3 stdlib. Hook loại `http` của Claude Code tự POST JSON vào server, nên không cần script hook.

## Chạy

```bash
python3 server.py                     # mở http://127.0.0.1:7777
python3 tools/replay.py               # (tuỳ chọn) bắn một chuỗi event giả để test pipeline
```

Merge `claude-settings.example.json` vào `.claude/settings.json` của project (hoặc `~/.claude/settings.json` để track mọi project), sửa đường dẫn `statusLine` thành đường dẫn tuyệt đối tới `statusline.py`, rồi dùng Claude Code như bình thường.

Mở `http://127.0.0.1:7777/?demo` để xem dữ liệu mô phỏng. Nếu không tìm thấy server, UI cũng tự chuyển sang demo.

## Cách nhận diện

| Hiển thị | Lấy từ hook |
|---|---|
| **Prompt** | `UserPromptSubmit` → kết thúc ở `Stop` |
| **Skill** | `PreToolUse` có `tool_name == "Skill"` (`tool_input.skill`). Nếu gõ trực tiếp `/skill-name` thì không có PreToolUse, nên tracker nhận diện qua prompt bắt đầu bằng `/` |
| **Agent** | `PreToolUse` có `tool_name == "Agent"` (bản cũ là `Task`), `tool_input.subagent_type`. Gắn với `SubagentStart/SubagentStop` qua `agent_id` |
| **Bước con của agent** | tool event có `agent_id` → lồng vào bên trong agent đó |
| **MCP** | `tool_name` dạng `mcp__<server>__<tool>` |
| **Trạng thái** | `đang cook` (chưa có Post) · `xong` (PostToolUse) · `toang` (PostToolUseFailure) · `bị ngắt` (`is_interrupt`) |

Workflow có 2 chế độ (nút **Graph / Timeline**):

**Graph** (mặc định) vẽ dạng node-canvas:
- Cột 1 là **Orchestrator** (Claude Code, luồng chính). Các cột sau là skill, agent và MCP server mà nó gọi, rồi tới những gì từng agent gọi bên trong.
- Tool thường không thành node riêng mà được tính vào **observed activities** của node cha, kèm chip như `Bash ×2` và `Read`.
- Lời gọi MCP được gộp theo server, mỗi server một node.
- Số trên mũi tên là thứ tự được gọi. Mũi tên vàng chuyển động khi đang chạy, đỏ khi lỗi.
- Mỗi card ghi trạng thái, số hook event và thời gian chạy.
- Có zoom (− / + / Vừa khung) và kéo chuột để di chuyển. Nút **Phóng to** mở graph trong pop-up toàn màn hình: graph tự vừa khung, vẫn cập nhật realtime, bấm Esc để đóng. Màn hình hẹp hơn 700px tự chuyển sang dạng cây dọc.

**Timeline** là luồng dọc chi tiết từng bước, theo các quy tắc:
- Các tool thường đứng liền nhau được gộp thành một cụm (bấm để mở ra).
- Các agent có thời gian chạy chồng lên nhau được xếp thành lane **song song**.
- Agent chạy nền (PostToolUse trả về trước khi agent xong) vẫn giữ trạng thái `đang cook` cho tới `SubagentStop`.
- **Focus mode** chỉ hiện skill, agent và MCP; tool thường thu lại thành một dòng đếm.
- Bấm vào bất kỳ node nào để xem input, response, lỗi, `tool_use_id` và `agent_id`.

## Ra chiến trường (gửi prompt từ UI)

Chọn project hoặc session trên top bar (đó là **chiến trường**: Claude chạy trong thư mục của project đó), chọn chiến thuật, gõ mệnh lệnh rồi bấm **Dứt** (hoặc ⌘/Ctrl + Enter). Server sẽ chạy:

```
claude -p --output-format stream-json --verbose --include-partial-messages \
       --permission-mode <chiến thuật> --permission-prompts none [--resume <session>]
```

- Lệnh chạy trong thư mục bạn chọn. Prompt được gửi qua stdin, nên không bao giờ bị hiểu nhầm thành flag.
- Câu trả lời stream về khung **Tình báo viên trả lời** từng chữ một. Khung có các chip tool đang chạy, và khi xong thì hiện thời gian, chi phí ước tính, số lượt, session và model. Có nút **Copy câu trả lời** và **Xem workflow** (nhảy tới graph của session đó).
- Hook của project vẫn chạy như khi bạn dùng terminal, nên graph, Projects và Vibe clock cập nhật luôn.
- Công tắc **Combo đánh tiếp** sẽ thêm `--resume <id>` để nối vào đúng session đang xem (nếu nó cùng chiến trường): Claude nhớ hết các mệnh lệnh trước, và nhãn `xN` cho biết đây là mệnh lệnh thứ mấy của combo.
- **Chiến hào** hiện git branch của thư mục đang chọn, kèm số file chưa commit và số commit lệch (↑/↓) so với upstream. Chip tự cập nhật khi đổi thư mục và sau mỗi trận.
- **Gõ `/` ở đầu mệnh lệnh** để hiện danh sách skill khả dụng của project: skill cá nhân, project, plugin (`/plugin:skill`), lệnh cũ trong `.claude/commands`, và các lệnh có sẵn dùng được với `-p` (`/model`, `/effort`, `/config`…). Bản bị đè hoặc có `user-invocable: false` sẽ bị ẩn. Dùng ↑/↓ để chọn, **Tab** hoặc Enter để điền, Esc để đóng.
- **Rút quân** gửi SIGINT để Claude kết thúc lượt gọn gàng. Sau 6 giây mà chưa dừng thì server gửi SIGTERM.

Chiến thuật xếp theo độ liều tăng dần:

| Chiến thuật | `--permission-mode` | Độ liều | Ý nghĩa |
|---|---|---|---|
| Chỉ đọc | `dontAsk` | 0 | Chặn mọi thao tác cần xin quyền |
| Trinh sát | `plan` | 1 | Chỉ đọc code và lên kế hoạch, không sửa gì (mặc định) |
| Sửa file | `acceptEdits` | 2 | Được sửa file và chạy lệnh file cơ bản. Lệnh shell khác vẫn cần `permissions.allow` |
| Auto | `auto` | 3 | Bộ phân loại tự duyệt từng thao tác |

Vì không có ai bấm duyệt quyền, thao tác nào cần quyền mà chiến thuật không cho phép sẽ bị chặn, và khung trả lời báo số thao tác bị chặn. `bypassPermissions` bị tắt, chỉ bật khi đặt `CCFLOW_ALLOW_BYPASS=1`.

**An toàn.** Endpoint `/api/run` khởi chạy Claude Code trên máy bạn, nên server chỉ nhận request khi:
- `Host` đúng là `127.0.0.1:<port>`, `localhost:<port>` hoặc `[::1]:<port>` (chặn DNS rebinding);
- `Origin` (nếu có) khớp với chính server;
- có header `X-CCFlow: 1` và body JSON. Trang web lạ không gửi được loại request này nếu không qua CORS preflight, mà server không bao giờ duyệt preflight.

| Env | Mặc định | |
|---|---|---|
| `CCFLOW_ENABLE_RUN` | `1` | Đặt `0` để tắt hẳn tính năng |
| `CCFLOW_RUN_ROOTS` | — | Chỉ cho chạy trong các thư mục này (phân tách bằng `:`) |
| `CCFLOW_CLAUDE_BIN` | `claude` trong PATH | Đường dẫn tới lệnh `claude` |
| `CCFLOW_ALLOW_BYPASS` | — | `1` để cho phép `bypassPermissions` |

## Phòng tác chiến (PRD trước khi code)

Bấm **Phòng tác chiến** trên top bar. Phòng biến một ý tưởng thành **Phương án tác chiến** (PRD), để Claude Code implement đúng ý, không phải đoán.

1. **Ý tưởng:** nhập concept và bối cảnh/ràng buộc (không bắt buộc). Chiến trường là project đang chọn trên top bar.
2. **Hội họp:** server chạy `claude -p --permission-mode dontAsk --append-system-prompt <đề bài của hội đồng>` trong thư mục project. Hội đồng 4 vai (Quân sư/PM, Tướng kỹ thuật/Tech Lead, Trinh sát/QA, Hoạ sĩ/UX) **chỉ đọc** code để hiểu bối cảnh, rồi trả về một khối JSON gồm 10 phần: mục tiêu, người dùng, phạm vi làm/không làm, user stories, yêu cầu chức năng, yêu cầu phi chức năng, thiết kế kỹ thuật (đúng tên file trong repo), tiêu chí nghiệm thu (checklist), rủi ro, kế hoạch. Kèm theo là các câu hỏi mở. Trong lúc họp, UI hiện các file đang được đọc. Có nút **Giải tán hội đồng** để dừng.
3. **Duyệt phương án:** với từng phần, bạn có thể
   - **Sửa** trực tiếp (Markdown);
   - **Bàn lại**: ghi góp ý, hội đồng viết lại *riêng phần đó*, có `--resume` để giữ ngữ cảnh cuộc họp;
   - quay về **Bản gốc**;
   - **Duyệt**.

   Sửa nội dung một phần đã duyệt sẽ tự bỏ duyệt phần đó. Bạn trả lời các câu hỏi mở để Claude khỏi phải đoán. Mọi thay đổi được tự lưu vào `data/prd/<id>.json`, và có thể mở lại các phương án cũ ở danh sách góc trên.

   Không làm nữa thì bấm **Huỷ bỏ** (góc dưới bên trái). Bạn xác nhận và ghi lý do nếu muốn. Phương án chuyển sang trạng thái *Đã huỷ*: các lượt bàn lại đang chạy bị dừng, Claude không thực hiện gì, và server từ chối sửa hay xuất quân hồ sơ này. Hồ sơ vẫn nằm trong kho, bấm **Khôi phục phương án** để duyệt tiếp từ chỗ cũ (các phần đã duyệt được giữ nguyên).
4. **Xuất quân:** chỉ mở khoá khi **mọi phần đã được duyệt** (server cũng kiểm tra lại). Phương án được ghi thành `docs/prd/<ngày>-<tên>.md` trong repo (có thể tắt, hoặc đổi đường dẫn, nhưng phải nằm trong project và không ghi đè file có sẵn). Mệnh lệnh *"Thực thi Phương án tác chiến trong file …"* được nạp vào **Ra chiến trường** cùng chiến thuật bạn chọn. **Bạn vẫn là người bấm Dứt.**

Các lượt họp và bàn lại có cùng các lớp bảo vệ với Ra chiến trường, và không chiếm khung Tình báo viên.

## Kho mìn (Đặt mìn / Gỡ mìn)

Bấm **Kho mìn** trên top bar để mở danh sách skill, agent, MCP server và plugin. Chọn project ở góc trên để xem thêm scope project/local của project đó.

| Loại | Scope (ưu tiên cao → thấp khi trùng tên) | Nơi lưu |
|---|---|---|
| Skills | managed → cá nhân (user) → project · plugin không bao giờ trùng (`/plugin:skill`) · đồng bộ từ claude.ai | `~/.claude/skills/<tên>/SKILL.md`, `.claude/skills/<tên>/SKILL.md` (+ lệnh cũ `.claude/commands/*.md`) |
| Agents | managed → project → cá nhân (user) → plugin · và 7 agent có sẵn | `.claude/agents/*.md`, `~/.claude/agents/*.md` |
| MCP | local → project → user → plugin | local và user: `~/.claude.json` · project: `.mcp.json` |
| Plugins | bật/tắt qua `enabledPlugins` trong settings | `~/.claude/plugins/` |

- Bản nào bị một bản cùng tên có độ ưu tiên cao hơn đè lên sẽ bị làm mờ và có ghi chú "bị đè".
- **Đặt mìn**
  - Skill/agent: tạo `SKILL.md` hoặc `<tên>.md` có frontmatter ở scope cá nhân hoặc project.
  - MCP: chạy lệnh chính thức `claude mcp add --scope local|project|user` (stdio kèm biến môi trường, hoặc http/sse kèm header).
- **Gỡ mìn** (bấm 2 lần để xác nhận)
  - Skill/agent không bị xoá hẳn mà được **chuyển vào** `~/.claude/ccflow-trash/<thời điểm>/`, nên lấy lại được.
  - MCP: chạy `claude mcp remove <tên> --scope <scope>`.
- Mục plugin, có sẵn, managed và đồng bộ chỉ để xem. UI ghi rõ cách gỡ từng loại, ví dụ `/plugin uninstall`.
- **Không bao giờ lộ secret:** với MCP, UI chỉ hiện *tên* biến môi trường và header, không hiện giá trị. Token trong URL cũng được che.
- Có cùng các lớp bảo vệ như Ra chiến trường (Host, Origin, header `X-CCFlow`). Đặt `CCFLOW_ENABLE_ARSENAL=0` để tắt hẳn.
- Sau khi đặt mìn, mở session Claude Code mới (hoặc chạy `/reload-skills`) để Claude nhận skill mới.

## Vibe clock (top bar)

- **Vibe từ** là giờ bạn gõ prompt đầu tiên trong ngày, tính trên mọi project. Thông báo tự động như `<task-notification>` không được tính.
- **Hôm nay** là thời gian làm việc thực. cc/flow gom các hook event trong ngày thành từng đoạn liên tục. Hễ quá `BREAK_GAP` (10 phút) không có hoạt động thì tính là nghỉ, nên giờ ngồi không bị cộng vào.
- **Liên tục X** là chuỗi làm không nghỉ hiện tại. Màu đổi theo độ dài chuỗi: dưới 1 giờ xanh lime, 1 giờ vàng, 1 giờ 30 cam, từ 2 giờ đỏ và nhấp nháy. Khi đang nghỉ, widget hiện "đang nghỉ X".
- Mỗi khi chuỗi chạm mốc 60, 90, 120, 150, 180 hoặc 240 phút, một toast nhắc nghỉ bật lên một lần. Câu nhắc thay đổi theo mốc (sửa trong mảng `VIBE_MSGS`).
- Bấm vào widget để mở chi tiết: giờ prompt đầu tiên, tổng giờ làm, chuỗi hiện tại, chuỗi dài nhất, số lần nghỉ, biểu đồ số phút làm việc theo từng giờ, và một câu tổng kết ngày (mảng `DAY_MSGS`).

## Projects (panel bên trái)

- Một **project** là thư mục bạn mở Claude Code. Nếu status line đã cấu hình, cc/flow lấy `workspace.project_dir` cùng tên repo git (`owner/name`) và worktree từ đó. Nếu chưa, nó dùng `cwd` đầu tiên mà hook gửi lên trong session.
- Danh sách project xếp theo lần hoạt động gần nhất. Mỗi project hiện số session, số prompt, thời gian hoạt động gần nhất, và một chấm vàng khi đang có prompt chạy.
- Bấm một project để lọc: dropdown session, số liệu thống kê và workflow chỉ còn của project đó. Tính năng "bám theo prompt mới" cũng chỉ nhảy trong project đang chọn. Bấm **Tất cả project** để bỏ lọc.
- Đầu khung Workflow có thanh project: tên, đường dẫn (thư mục home rút gọn thành `~`), repo, worktree, thư mục con đang làm việc nếu khác thư mục gốc, model và session id. Nút **Copy path** để copy đường dẫn project.

## Tài khoản & Quota (panel bên phải)

- **Tài khoản**: server đọc tên, email, tổ chức và loại gói từ khối `oauthAccount` mà Claude Code lưu trong `~/.claude.json` (hoặc `$CLAUDE_CONFIG_DIR/.claude.json`). Server **chỉ** lấy các trường định danh này, không đọc token hay credential. Có thể ghi đè bằng `CCFLOW_ACCOUNT_NAME` / `CCFLOW_ACCOUNT_EMAIL`.
- **Quota**: Claude Code đẩy JSON phiên làm việc vào script status line, trong đó có `rate_limits.five_hour` (Current session) và `rate_limits.seven_day` (This week). Mỗi cửa sổ gồm `used_percentage` và `resets_at`. `statusline.py` chuyển dữ liệu này về `POST /usage` (timeout 0.4s, lỗi thì bỏ qua) và in ra một status line gọn: `Opus · ctx 31% · 5h 63% · 7d 86%`.
- Dữ liệu quota chỉ có với gói Pro, Max hoặc Ultra (hoặc khi đi qua gateway có spend limit), và chỉ xuất hiện sau phản hồi đầu tiên của phiên. Status line chạy theo sự kiện. Muốn số liệu cập nhật cả lúc Claude đang rảnh thì thêm `"refreshInterval": 30`.
- Hai thanh được đặt tên **Mana đang dứt** (phiên 5 giờ) và **Nhớt tuần này** (7 ngày). Thanh thể hiện phần **còn lại** (100% − đã dùng) nên **giảm dần** khi dùng. Màu đổi theo phần còn lại: trên 50% xanh lime, 21–50% vàng, từ 20% trở xuống đỏ và nhấp nháy. Mỗi thanh có thang trạng thái riêng, khoảng mỗi 10% đổi một câu và hai thanh không trùng câu nào: **Mana** theo phong cách game thủ, **Nhớt** theo kiểu dân chạy xe máy, spend limit thì nói chuyện cái ví. Khi đổi mức, dòng trạng thái lắc nhẹ. Muốn sửa câu thì sửa mảng `MOODS` trong `ui/index.html`. Thanh có vạch mốc 50% và 20%, đồng hồ đếm ngược tới lúc reset, và chạy hiệu ứng từ giá trị cũ sang giá trị mới.

## Cấu hình

| Env | Mặc định | |
|---|---|---|
| `CCFLOW_PORT` | `7777` | |
| `CCFLOW_HOST` | `127.0.0.1` | Giữ localhost: payload hook chứa prompt, đường dẫn và output |
| `CCFLOW_TOKEN` | — | Nếu đặt, `/hook` yêu cầu header `Authorization: Bearer <token>`. Thêm `"headers": {"Authorization": "Bearer $CCFLOW_TOKEN"}, "allowedEnvVars": ["CCFLOW_TOKEN"]` vào từng hook |
| `CCFLOW_LOG` | `data/events.jsonl` | Lịch sử được nạp lại khi khởi động |
| `CCFLOW_MAX_EVENTS` | `20000` | |

Server chỉ giữ các trường cần thiết và cắt các field lớn (khoảng 2 KB) trước khi lưu.

## An toàn khi server tắt

Hook `http` lỗi hoặc timeout (`timeout: 2`) thì Claude Code vẫn chạy tiếp, trừ khi bạn đặt `onFailure: "block"`. Tắt tracker không làm hỏng phiên làm việc.

## Design system (ui-ux-pro-max)

- Style: **Neubrutalism** (style mà data của skill gắn tag "Gen Z") trên nền **Dark Mode dev-tool** (palette "Developer Tool / IDE")
- Font: Space Grotesk (heading) + DM Sans (body) + JetBrains Mono (code/label)
- Màu theo loại node: skill `#C6FF3D` · agent `#FF4FA3` · MCP `#3DE8FF` · tool `#B9B9FF` · prompt `#FFE14D`
- Theo các rule của skill: trạng thái luôn có icon và chữ (không chỉ dựa vào màu), icon SVG thay cho emoji, vùng chạm ≥44px, có focus ring, tôn trọng `prefers-reduced-motion`, mobile-first và không cuộn ngang

## Mở rộng

- Thêm event (ví dụ `TaskCreated`, `PreCompact`): thêm vào settings, rồi thêm một `case` trong `ingest()` ở `ui/index.html`.
- Gửi về backend khác (OTel, Kafka…): thay `Hub.publish()` trong `server.py`.
