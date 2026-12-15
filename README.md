# cc/flow · Soi Claude

**Xem Claude Code đang làm gì, theo thời gian thực.** Mỗi prompt bạn gõ được vẽ thành một sơ đồ: Claude gọi skill nào, giao việc cho agent nào, dùng MCP tool nào, bước nào xong, bước nào lỗi. Bạn cũng có thể ra lệnh cho Claude, lên kế hoạch (PRD) và cài skill/MCP ngay trên giao diện này.

![cc/flow: thống kê, projects, sơ đồ workflow, tài khoản và quota](docs/screenshots/overview.png)

> Python 3.9+ · không cần cài thư viện nào · chạy hoàn toàn trên máy bạn (`127.0.0.1`)

---

## Có gì trong cc/flow?

| | Tính năng | Bạn làm được gì |
|---|---|---|
| 🕸️ | **Workflow graph & Timeline** | Thấy từng prompt biến thành chuỗi skill → agent → MCP → tool, kèm trạng thái và thời gian chạy của từng bước |
| ⚔️ | **Ra chiến trường** | Gõ lệnh cho Claude Code ngay trên web, chọn mức quyền, xem câu trả lời stream về từng chữ |
| 🧠 | **Phòng tác chiến** | Biến một ý tưởng thành PRD: hội đồng đọc code, viết phương án; bạn duyệt từng phần rồi mới giao Claude làm |
| 🎖️ | **Doanh trại chỉ huy** | Chọn 2–6 chỉ huy (BA/PO, Principal Engineer, DevOps, SRE, AppSec, Pentester…) cho hội đồng, tự chiêu mộ chỉ huy, và nạp SKILL làm **buff** để chỉ huy đánh **combo** |
| 🧨 | **Kho mìn** | Xem toàn bộ skill, agent, MCP, plugin đang có và scope của chúng; cài hoặc gỡ chỉ bằng vài cú bấm |
| 📁 | **Projects & session** | Gom các session theo thư mục project, lọc và chuyển qua lại nhanh |
| ⏱️ | **Vibe clock** | Giờ bắt đầu làm, tổng giờ làm thực, chuỗi làm liên tục và lời nhắc nghỉ giải lao |
| 🔋 | **Tài khoản & quota** | Còn bao nhiêu % quota phiên 5 giờ và tuần này, bao lâu nữa reset |

---

## Chạy trong 3 bước

### Bước 0. Cần có

- **Python 3.9 trở lên.** Kiểm tra: `python3 --version` (Windows: `python --version`).
- **Claude Code** đã cài và đăng nhập. Kiểm tra: `claude --version`.
  *Chỉ muốn xem thử giao diện? Không cần Claude Code, nhảy tới [Xem thử không cần Claude Code](#xem-thử-không-cần-claude-code).*

### Bước 1. Tải về và bật server

```bash
git clone https://github.com/khanhnguyen-david/cc-flow.git
cd cc-flow
python3 server.py
```

Server chạy rồi thì terminal sẽ có **lính gác trình diện**: đội mũ sắt, cầm ống nhòm, ló lên khỏi bao cát, kèm logo cc/flow và một câu bựa ngẫu nhiên:

![Console khi bật server: lính gác cầm ống nhòm, logo cc/flow và bảng thông tin](docs/screenshots/console.png)


Bảng thông tin cho biết:

| Dòng | Ý nghĩa |
|---|---|
| **Mở giao diện** | Địa chỉ để mở cc/flow trên trình duyệt |
| **Hook endpoint** | Nơi Claude Code gửi sự kiện tới (`setup_hooks.py` điền sẵn cho bạn) |
| **Nhật ký** | File lưu lịch sử. Chạy lại server thì hiện thêm số sự kiện cũ đã nạp lại |
| **Ra chiến trường** | `sẵn sàng`, hoặc `đang tắt` nếu bạn đặt `CCFLOW_ENABLE_RUN=0` |
| **Rút quân** | Bấm `Ctrl + C` để tắt server. Lính gác sẽ chào tạm biệt bằng một câu ngẫu nhiên |

Mở **http://127.0.0.1:7777** trên trình duyệt và để cửa sổ terminal này chạy suốt lúc dùng.

<details>
<summary>Console không hiện màu, hoặc hiện ký tự lạ?</summary>

- Màu chỉ bật khi chạy trong terminal thật. Khi ghi ra file (`python3 server.py > log.txt`) chữ được in trơn. Muốn tắt màu hẳn thì đặt `NO_COLOR=1`.
- Trên Windows, màu được bật tự động. Nếu console không hiển thị được ký tự khối (ví dụ bảng mã cũ), lính gác và logo tự chuyển sang bản ASCII thuần. Server vẫn chạy bình thường, không bị lỗi vì font chữ.
</details>

### Bước 2. Nối Claude Code với cc/flow

Mở **một terminal khác**, vào thư mục `cc-flow` và chạy:

```bash
python3 tools/setup_hooks.py
```

Lệnh này thêm hooks của cc/flow vào `~/.claude/settings.json`, nên **mọi project** đều được theo dõi.

- Hooks và cài đặt có sẵn của bạn được **giữ nguyên**. File cũ được sao lưu thành `settings.json.bak-<thời điểm>` trước khi ghi.
- Chạy lại nhiều lần cũng không bị thêm trùng.
- Nếu bạn chưa có status line, lệnh sẽ cài status line của cc/flow để hiện quota. Nếu đã có, nó giữ nguyên và in hướng dẫn.

Các biến thể hay dùng:

| Muốn | Lệnh |
|---|---|
| Chỉ theo dõi **một** project | `python3 tools/setup_hooks.py --project /đường/dẫn/tới/project` |
| Xem trước sẽ đổi gì, chưa ghi | `python3 tools/setup_hooks.py --dry-run` |
| Dùng cổng khác 7777 | `python3 tools/setup_hooks.py --port 8080` (và bật server bằng `CCFLOW_PORT=8080 python3 server.py`) |
| Thay status line đang có bằng của cc/flow | `python3 tools/setup_hooks.py --force-statusline` (status line cũ được cất lại, `--remove` sẽ trả về) |
| **Gỡ cc/flow ra** | `python3 tools/setup_hooks.py --remove` |

<details>
<summary>Thích tự sửa file settings bằng tay?</summary>

Mở `claude-settings.example.json`, chép phần `hooks` và `statusLine` vào `~/.claude/settings.json` (mọi project) hoặc `.claude/settings.json` (một project). Sửa `/ABSOLUTE/PATH/TO/cc-flow/statusline.py` thành đường dẫn thật trên máy bạn. Nếu file đã có sẵn khối `hooks`, hãy gộp từng event vào chứ đừng ghi đè.
</details>

### Bước 3. Dùng Claude Code như bình thường

Mở **một session Claude Code mới** (session đang mở từ trước sẽ không nhận hooks mới) và gõ một prompt bất kỳ:

```bash
cd ~/du-an-cua-ban
claude
```

Quay lại tab **http://127.0.0.1:7777**: project của bạn hiện ở panel trái, sơ đồ workflow tự vẽ ra khi Claude làm việc. Xong!

### Kiểm tra nhanh nếu chưa thấy gì

```bash
python3 tools/replay.py
```

Lệnh này bắn một chuỗi sự kiện giả vào server. Nếu graph hiện ra, cc/flow chạy đúng, và vấn đề nằm ở khâu nối hooks (xem [Lỗi thường gặp](#lỗi-thường-gặp)).

### Xem thử không cần Claude Code

Bật server rồi mở **http://127.0.0.1:7777/?demo**: mọi tính năng chạy bằng dữ liệu mô phỏng. Nếu mở `ui/index.html` mà không có server, giao diện cũng tự chuyển sang chế độ demo.

---

## Tham quan giao diện

> Ảnh chụp từ chế độ demo với dữ liệu mẫu.

### 🕸️ Workflow graph & Timeline

Cột đầu là **Orchestrator** (Claude Code). Các cột sau là skill, agent, MCP server mà nó gọi, rồi tới những gì từng agent gọi bên trong. Số trên mũi tên là thứ tự gọi; mũi tên vàng chuyển động là đang chạy, đỏ là lỗi. Tool thường (Read, Bash…) được gộp vào node cha thành các chip như `Bash ×2`.

- **Phóng to** mở graph toàn màn hình, vẫn cập nhật realtime (Esc để đóng).
- **Timeline** cho luồng dọc chi tiết: agent chạy song song được xếp thành lane riêng, tool liền nhau gộp thành cụm.
- **Focus mode** chỉ giữ skill, agent và MCP.
- Bấm vào bất kỳ node nào để xem input, output và lỗi.

| Graph toàn màn hình | Timeline |
|---|---|
| ![Workflow graph toàn màn hình](docs/screenshots/graph-fullscreen.png) | ![Workflow timeline](docs/screenshots/timeline.png) |

Trạng thái: **đang cook** (đang chạy) · **xong** · **toang** (lỗi) · **bị ngắt**.

### ⚔️ Ra chiến trường

Ra lệnh cho Claude Code ngay trên web.

1. Chọn project trên thanh trên cùng (đó là **chiến trường**: Claude chạy trong thư mục này).
2. Chọn **chiến thuật**, tức mức quyền của Claude, xếp từ an toàn tới liều:

   | Chiến thuật | Claude được làm gì |
   |---|---|
   | Chỉ đọc | Chặn mọi thao tác cần xin quyền |
   | Trinh sát *(mặc định)* | Đọc code và lên kế hoạch, không sửa file |
   | Sửa file | Sửa file, tạo thư mục; lệnh shell lạ vẫn bị chặn |
   | Auto | Tự quyết, có bộ phân loại duyệt từng bước |

3. Gõ mệnh lệnh và bấm **Dứt** (hoặc `⌘/Ctrl + Enter`). Câu trả lời stream về khung **Tình báo viên trả lời**, kèm thời gian, chi phí, số lượt.

Mẹo:
- Gõ `/` ở đầu để chọn skill, dùng **Tab** để điền.
- Bật **Combo đánh tiếp** để Claude nhớ các lệnh trước trong cùng session.
- **Chiến hào** cho biết nhánh git và số file chưa commit.
- **Rút quân** để dừng giữa chừng.

![Ra chiến trường và Tình báo viên trả lời](docs/screenshots/ra-chien-truong.png)

### 🧠 Phòng tác chiến: từ ý tưởng tới PRD

*"Nơi thảo luận những chiến lược xạo lìn nhất quả đất."* Bấm **Phòng tác chiến** trên thanh trên cùng, rồi đi qua 4 bước:

| Bước | Chuyện gì xảy ra |
|---|---|
| **1. Ý tưởng** | Bạn mô tả tính năng muốn làm, thêm bối cảnh hoặc ràng buộc nếu có |
| **2. Hội họp** | Các chỉ huy bạn chọn (mặc định: Quân sư/PM, Tướng kỹ thuật/Tech Lead, Trinh sát/QA, Hoạ sĩ/UX) **chỉ đọc** code của project rồi viết phương án gồm 10 phần, kèm các câu hỏi mở |
| **3. Duyệt phương án** | Với từng phần: **Duyệt**, **Sửa** trực tiếp, hoặc **Bàn lại** (ghi góp ý, hội đồng viết lại riêng phần đó). Trả lời câu hỏi mở. Không làm nữa thì **Huỷ bỏ**, có thể **Khôi phục** sau |
| **4. Xuất quân** | Khi mọi phần đã duyệt: lưu PRD thành `docs/prd/<ngày>-<tên>.md` trong repo (có thể tắt), chọn chiến thuật, rồi nạp mệnh lệnh sang Ra chiến trường. **Bạn vẫn là người bấm Dứt.** |

| 1. Ý tưởng | 2. Hội họp |
|---|---|
| ![Phòng tác chiến: nhập ý tưởng](docs/screenshots/phong-tac-chien-y-tuong.png) | ![Phòng tác chiến: hội đồng đang họp và đọc code](docs/screenshots/phong-tac-chien-hop.png) |
| **3. Duyệt phương án** | **4. Xuất quân** |
| ![Phòng tác chiến: duyệt từng phần của phương án](docs/screenshots/phong-tac-chien-duyet.png) | ![Phòng tác chiến: chọn chiến thuật, kiểm tra trước giờ G và xuất quân](docs/screenshots/xuat-quan.png) |

Mọi thay đổi tự lưu vào `data/prd/`. Các phương án cũ mở lại được từ danh sách ở góc trên.

### 🎖️ Doanh trại: chọn chỉ huy cho hội đồng

Ở bước 1, bấm **Điều quân** để mở Doanh trại và chọn **2 đến 6 chỉ huy** cho buổi họp. Sau đó **kéo thả các thẻ trong "Hội đồng hôm nay" để xếp thứ tự ra trận**: hội đồng làm việc tuần tự từ chỉ huy số 1 đến số cuối. Mỗi người đọc kết quả của những người trước rồi mới góp ý, và skill/buff của ai chạy đúng ở bước của người đó. Trên máy tính, bạn kéo thẳng thẻ bằng chuột. Trên điện thoại, kéo bằng nút ⠿ ở góc thẻ. Muốn dùng bàn phím thì Tab tới nút ⠿ rồi bấm phím mũi tên (Home/End để đưa lên đầu hoặc xuống cuối); Esc để huỷ khi đang kéo. Thứ tự được ghi nhớ cho lần sau và hiện dạng số trên Biên bản họp kín. Mỗi chỉ huy mang theo chuyên môn, checklist cần soi và các phần PRD mình phụ trách. Tất cả được đưa thẳng vào đề bài của hội đồng, nên phương án phản ánh đúng góc nhìn của từng người.

| Chỉ huy | Vai trò IT | Soi kỹ điều gì |
|---|---|---|
| Quân sư | Product Manager | Vấn đề có thật không, người dùng chính, cái gì không làm |
| Lính mở đường | Business Analyst / Product Owner | Quy tắc nghiệp vụ, user story chuẩn INVEST, Given/When/Then |
| Hoạ sĩ | UX/UI Designer | Đủ trạng thái màn hình, accessibility, số bước tối thiểu |
| Tướng kỹ thuật | Tech Lead | File/module bị đụng, tái dùng code có sẵn, migration |
| Biệt đội giải quyết chiến trường | Principal / Staff Engineer | Điểm gãy khi tải x10, idempotency, ADR |
| Trinh sát | QA Engineer | Tiêu chí nghiệm thu đo được, case biên, test tự động |
| Công binh hạ tầng | DevOps / Platform Engineer | Biến môi trường, deploy & rollback, feature flag |
| Quân y trực chiến | SRE / Incident Response | Metric, alert, runbook, SLO |
| Đội phòng không | Application Security Engineer | Authz từng endpoint, validate input ở server, secrets không lọt log |
| Đội đỏ | Red Team / Penetration Tester | Abuse case, IDOR, injection, race condition |
| Tình báo chuỗi cung ứng | Software Supply Chain Security | Dependency đáng tin, lockfile, giấy phép |
| Quân pháp | Security Compliance & Privacy | Dữ liệu cá nhân, thời gian lưu trữ, audit log |
| Hậu cần dữ liệu | Data Engineer | Schema migration, backfill, tracking event |

Muốn góc nhìn khác? Bấm **Chiêu mộ chỉ huy mới** (hoặc **Nhân bản** một chỉ huy có sẵn) rồi điền mật danh, vai trò IT, binh chủng, chân dung, chuyên môn, checklist, các phần PRD phụ trách và Claude Code skill muốn dùng khi họp. Khung **Xem trước** cho thấy đúng đoạn đề bài sẽ gửi hội đồng. Chỉ huy tự chiêu mộ được lưu trong `data/commanders.json`; đội hình đã chọn được trình duyệt ghi nhớ cho lần sau.

| Doanh trại | Chiêu mộ chỉ huy mới |
|---|---|
| ![Doanh trại: chọn chỉ huy theo binh chủng](docs/screenshots/doanh-trai.png) | ![Chiêu mộ: điền chuyên môn, checklist và xem trước đề bài](docs/screenshots/chieu-mo.png) |

#### ⚡ Buff và combo

Mỗi chỉ huy (kể cả chỉ huy có sẵn) nạp được **tối đa 3 buff**. Một buff là một SKILL, nạp theo một trong ba cách:

- **Tải file `.md`**: ví dụ một file `SKILL.md`. Tên và mô tả được đọc tự động từ phần frontmatter.
- **Dán SKILL**: dán quy trình, checklist hay tiêu chuẩn của team.
- **Skill đã cài**: chọn một Claude Code skill có trong Kho mìn. Nội dung `SKILL.md` được đọc mới nhất lúc hội đồng bắt đầu họp.

Mỗi buff là một **vũ khí**: app tự chọn theo chủ đề của SKILL, và bạn bấm vào vũ khí để đổi sang món khác trong 12 món.

| Vũ khí | Tự gán cho SKILL về |
|---|---|
| Kiếm | Bảo mật: OWASP, ASVS, threat model, XSS, IDOR, auth… |
| Nỏ | Tuân thủ & quyền riêng tư: GDPR, PCI, ISO 27001, SOC 2, audit |
| Bom | Sự cố & giám sát: SRE, alert, on-call, runbook |
| Tên lửa | Hiệu năng: load test, latency, cache, CDN |
| Cung tên | Kiểm thử: QA, E2E, Playwright, Jest… |
| Búa chiến | DevOps & hạ tầng: CI/CD, Terraform, Kubernetes, Docker |
| Giáo | Dữ liệu: SQL, ETL/ELT, schema, migration, dbt |
| Dao găm | Review code: PR, lint, refactor |
| Boomerang | UX/UI: design, WCAG, Figma |
| Chuỳ gai | API & backend |
| Rìu | Sản phẩm & nghiệp vụ: user story, backlog, yêu cầu |
| Phi tiêu | Những SKILL còn lại |

Từ **2 buff đang bật** trở lên, chỉ huy đánh **combo**: dùng các buff nối tiếp theo thứ tự bạn sắp xếp, kết quả buff trước là đầu vào của buff sau. Ví dụ Đội phòng không: `OWASP ASVS L2 ➜ threat-model ➜ review-pr`. Thanh **Sức mạnh** tăng theo số buff (Lính trơn → Có buff → Combo x2 → Tuyệt kỹ x3). Chỉ huy có buff được đánh dấu bằng hào quang và huy hiệu ⚡ trong hội đồng và trên Biên bản họp kín.

Mỗi buff tối đa 6.000 ký tự, cả hội đồng tối đa 48.000 ký tự. Buff có thể tắt tạm mà không phải xoá. Buff chỉ bổ sung cách làm việc: hội đồng vẫn chỉ đọc code và không sửa file. Buff được lưu cùng chỉ huy trong `data/commanders.json`.

![Nạp buff: 3 SKILL đánh combo cho Đội phòng không](docs/screenshots/nap-buff.png)

### 🧨 Kho mìn: skills, agents, MCP

Bấm **Kho mìn** để xem mọi skill, agent, MCP server và plugin đang có, kèm **scope** của từng cái (cá nhân, project, local, plugin…). Bản bị một bản cùng tên ưu tiên cao hơn đè lên sẽ bị làm mờ.

- **Đặt mìn** để cài skill/agent mới, hoặc thêm MCP server (qua lệnh chính thức `claude mcp add`).
- **Gỡ mìn** để gỡ: skill/agent được chuyển vào `~/.claude/ccflow-trash/` (lấy lại được), MCP gỡ qua `claude mcp remove`.
- Giá trị secret của MCP (biến môi trường, header, token) **không bao giờ** hiện trên giao diện.

| Skills | MCP và thứ tự ưu tiên |
|---|---|
| ![Kho mìn: danh sách skills theo scope](docs/screenshots/kho-min.png) | ![Kho mìn: MCP server, bản bị đè được làm mờ](docs/screenshots/kho-min-mcp.png) |

### 📁 Projects, ⏱️ Vibe clock, 🔋 Quota

- **Projects** (panel trái): mỗi thư mục bạn mở Claude Code là một project. Bấm để lọc graph và số liệu theo project đó.
- **Vibe clock** (thanh trên cùng): giờ gõ prompt đầu tiên hôm nay, tổng giờ làm thực (nghỉ quá 10 phút không tính), chuỗi làm liên tục đổi màu theo độ dài. Làm 1–2 tiếng không nghỉ sẽ có lời nhắc đi giãn gân cốt.
- **Quota** (panel phải): **Mana đang dứt** (phiên 5 giờ) và **Nhớt tuần này** (7 ngày) hiện phần **còn lại**, kèm đồng hồ đếm ngược tới lúc reset. Cần status line của cc/flow và gói Pro/Max.

| Projects và session | Vibe clock | Tài khoản và quota |
|---|---|---|
| ![Projects và dropdown session](docs/screenshots/projects-sessions.png) | ![Vibe clock](docs/screenshots/vibe-clock.png) | ![Tài khoản và quota](docs/screenshots/account-quota.png) |

### 📱 Trên điện thoại

Giao diện co giãn tới màn hình 390px, không cuộn ngang.

<img src="docs/screenshots/mobile.png" alt="cc/flow trên điện thoại" width="320">

---

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| Gõ prompt trong Claude Code nhưng cc/flow không hiện gì | 1. Server còn chạy không? 2. Đã chạy `tools/setup_hooks.py` chưa? 3. Mở **session Claude Code mới**, session cũ không nhận hooks. 4. Chạy `python3 tools/replay.py`: nếu graph hiện ra thì lỗi nằm ở hooks |
| Console báo **"Cổng 7777 đã có đứa khác đóng quân rồi"** | Cổng 7777 đang bị chiếm, thường do cc/flow đang chạy ở một cửa sổ khác. Tắt cửa sổ đó, hoặc dùng hai lệnh console in sẵn để đổi cổng: `CCFLOW_PORT=7778 python3 server.py` và `python3 tools/setup_hooks.py --port 7778` |
| Quota (Mana / Nhớt) trống | Cần status line của cc/flow (chạy `setup_hooks.py`, hoặc `--force-statusline` nếu bạn đã có status line riêng). Quota chỉ có với gói Pro/Max và chỉ hiện sau câu trả lời đầu tiên của phiên |
| Ra chiến trường báo không tìm thấy `claude` | Lệnh `claude` không có trong PATH của terminal chạy server. Chỉ đường: `CCFLOW_CLAUDE_BIN=/đường/dẫn/tới/claude python3 server.py` |
| Claude báo "thao tác bị chặn" | Chiến thuật đang chọn không cho phép thao tác đó. Chọn mức cao hơn (ví dụ Sửa file) rồi Dứt lại |
| Giao diện hiện chữ "DEMO MODE" | Trang không kết nối được server: kiểm tra server còn chạy và bạn đang mở đúng `http://127.0.0.1:<cổng>` |
| Muốn tắt cc/flow | Tắt server (`Ctrl + C`) là đủ: Claude Code vẫn chạy bình thường khi hook không gửi được. Gỡ hẳn: `python3 tools/setup_hooks.py --remove` |

---

## Cấu hình

Tất cả đều là biến môi trường, đặt trước lệnh chạy server, ví dụ `CCFLOW_PORT=8080 python3 server.py`. Trên Windows (PowerShell): `$env:CCFLOW_PORT=8080; python server.py`.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `CCFLOW_PORT` | `7777` | Cổng của server |
| `CCFLOW_HOST` | `127.0.0.1` | Nên giữ localhost vì dữ liệu hook chứa prompt và nội dung code |
| `CCFLOW_TOKEN` | — | Bắt buộc header `Authorization: Bearer <token>` khi gửi hook |
| `CCFLOW_LOG` | `data/events.jsonl` | Nơi lưu lịch sử sự kiện (nạp lại khi khởi động) |
| `CCFLOW_MAX_EVENTS` | `20000` | Số sự kiện tối đa giữ lại |
| `CCFLOW_PRD_DIR` | `data/prd` | Nơi lưu các phương án của Phòng tác chiến |
| `CCFLOW_COMMANDERS_FILE` | `data/commanders.json` | Nơi lưu các chỉ huy tự chiêu mộ |
| `CCFLOW_CLAUDE_BIN` | `claude` trong PATH | Đường dẫn tới lệnh `claude` |
| `CCFLOW_ENABLE_RUN` | `1` | `0` để tắt Ra chiến trường và Phòng tác chiến |
| `CCFLOW_RUN_ROOTS` | — | Chỉ cho Claude chạy trong các thư mục này (phân tách bằng `:`) |
| `CCFLOW_ALLOW_BYPASS` | — | `1` để cho phép chế độ `bypassPermissions` (mặc định bị khoá) |
| `CCFLOW_ENABLE_ARSENAL` | `1` | `0` để tắt cài/gỡ trong Kho mìn |
| `CCFLOW_ACCOUNT_NAME` / `CCFLOW_ACCOUNT_EMAIL` | — | Ghi đè tên và email hiển thị |

---

## An toàn và dữ liệu

- **Chỉ chạy trên máy bạn.** Server nghe ở `127.0.0.1`. Các thao tác có tác động (chạy Claude, cài/gỡ skill, ghi PRD) chỉ nhận request từ chính trang cc/flow: kiểm tra `Host`, `Origin` và header riêng `X-CCFlow`, chống trang web lạ và DNS rebinding.
- **Không đụng tới credential.** Thông tin tài khoản chỉ lấy tên, email, tổ chức, loại gói từ `~/.claude.json`, không đọc token.
- **Dữ liệu nằm trong `data/`** (lịch sử prompt, PRD, chỉ huy tự chiêu mộ) và đã được `.gitignore`, không bao giờ bị commit.
- **Không làm hỏng Claude Code.** Nếu server tắt, hook chỉ hết thời gian chờ (2 giây) và Claude Code chạy tiếp như thường.

---

## Cấu trúc thư mục

```
cc-flow/
├── server.py                    # server HTTP + SSE (chỉ dùng thư viện chuẩn Python)
├── banner.py                    # lính gác, logo và câu bựa in ra console khi bật/tắt server
├── runner.py                    # chạy `claude -p` cho Ra chiến trường
├── prd.py                       # Phòng tác chiến: họp, bàn lại, xuất PRD
├── commanders.py                # Doanh trại: lưu chỉ huy tự chiêu mộ, soạn đề bài cho hội đồng
├── arsenal.py                   # Kho mìn: đọc/cài/gỡ skill, agent, MCP; thông tin git
├── statusline.py                # status line: gửi quota về server, in dòng trạng thái gọn
├── ui/index.html                # toàn bộ giao diện (một file, không build)
├── tools/
│   ├── setup_hooks.py           # nối / gỡ Claude Code với cc/flow
│   └── replay.py                # bắn sự kiện giả để kiểm tra
├── claude-settings.example.json # mẫu settings để tự sửa tay
└── data/                        # lịch sử & PRD (tự tạo, không commit)
```

```
Claude Code ──(HTTP hooks)──▶ server.py ──(SSE)──▶ ui/index.html
   PreToolUse / PostToolUse      lưu data/events.jsonl    workflow + thống kê
   SubagentStart / Stop …        127.0.0.1:7777
```

---

<details>
<summary><b>Chi tiết kỹ thuật</b> (cách nhận diện, lệnh chạy, scope, quota…)</summary>

### Cách nhận diện từ hook

| Hiển thị | Lấy từ hook |
|---|---|
| **Prompt** | `UserPromptSubmit` → kết thúc ở `Stop` |
| **Skill** | `PreToolUse` có `tool_name == "Skill"` (`tool_input.skill`). Gõ thẳng `/skill-name` thì không có PreToolUse, nên nhận diện qua prompt bắt đầu bằng `/` |
| **Agent** | `PreToolUse` có `tool_name == "Agent"` (bản cũ là `Task`), `tool_input.subagent_type`, ghép với `SubagentStart/SubagentStop` qua `agent_id` |
| **Bước con của agent** | Tool event có `agent_id` được lồng vào agent đó |
| **MCP** | `tool_name` dạng `mcp__<server>__<tool>` |
| **Trạng thái** | `đang cook` (chưa có Post) · `xong` (PostToolUse) · `toang` (PostToolUseFailure) · `bị ngắt` (`is_interrupt`) |

### Lệnh mà Ra chiến trường chạy

```
claude -p --output-format stream-json --verbose --include-partial-messages \
       --permission-mode <chiến thuật> --permission-prompts none [--resume <session>]
```

Prompt được gửi qua stdin nên không bao giờ bị hiểu nhầm thành flag. Chiến thuật ứng với `--permission-mode`: Chỉ đọc = `dontAsk`, Trinh sát = `plan`, Sửa file = `acceptEdits`, Auto = `auto`. **Rút quân** gửi SIGINT, sau 6 giây chưa dừng thì gửi SIGTERM. Phòng tác chiến họp bằng `claude -p --permission-mode dontAsk --append-system-prompt <đề bài hội đồng>`; Bàn lại dùng `--resume` để giữ ngữ cảnh cuộc họp.

### Scope trong Kho mìn

| Loại | Thứ tự ưu tiên khi trùng tên | Nơi lưu |
|---|---|---|
| Skills | managed → cá nhân → project · plugin luôn có tiền tố `plugin:skill` | `~/.claude/skills/<tên>/SKILL.md`, `.claude/skills/<tên>/SKILL.md`, lệnh cũ `.claude/commands/*.md` |
| Agents | managed → project → cá nhân → plugin · và 7 agent có sẵn | `.claude/agents/*.md`, `~/.claude/agents/*.md` |
| MCP | local → project → user → plugin | local và user: `~/.claude.json` · project: `.mcp.json` |
| Plugins | bật/tắt qua `enabledPlugins` | `~/.claude/plugins/` |

Sau khi đặt mìn, mở session Claude Code mới để Claude nhận skill mới.

### Quota và status line

Claude Code đẩy JSON phiên làm việc vào status line, gồm `rate_limits.five_hour` và `rate_limits.seven_day`. `statusline.py` chuyển phần này về `POST /usage` (timeout 0,4 giây, lỗi thì bỏ qua) và in một dòng gọn: `Opus · ctx 31% · mana còn 63% · nhớt còn 86%`. Muốn số liệu cập nhật cả lúc Claude rảnh, thêm `"refreshInterval": 30` vào `statusLine`. Câu bình luận vui theo từng mức quota nằm trong mảng `MOODS` của `ui/index.html`; câu nhắc nghỉ nằm trong `VIBE_MSGS`.

### Mở rộng

- Theo dõi thêm event (ví dụ `PreCompact`): thêm vào settings, rồi thêm một `case` trong `ingest()` ở `ui/index.html`.
- Gửi sự kiện sang hệ thống khác (OpenTelemetry, Kafka…): thay `Hub.publish()` trong `server.py`.

### Design system

Theo skill ui-ux-pro-max: phong cách **Neubrutalism** trên nền tối kiểu dev-tool. Font Space Grotesk (tiêu đề), DM Sans (nội dung), JetBrains Mono (code). Màu theo loại node: skill `#C6FF3D` · agent `#FF4FA3` · MCP `#3DE8FF` · tool `#B9B9FF` · prompt `#FFE14D`. Trạng thái luôn có icon và chữ, vùng chạm tối thiểu 44px, có focus ring, tôn trọng `prefers-reduced-motion`.

</details>
