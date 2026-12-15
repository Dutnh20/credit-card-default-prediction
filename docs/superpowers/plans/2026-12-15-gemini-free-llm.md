# Chuyển phần LLM sang Gemini (gói miễn phí) – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thay Claude API bằng Gemini Developer API (gói free) cho ba tính năng AI (giải thích rủi ro, hỏi đáp tài liệu, agent), giữ nguyên hành vi, API và dashboard.

**Architecture:** Chỉ thay lớp gọi LLM trong ba notebook `src/llm/explainer`, `src/rag/assistant` và `src/agent/agent`, cùng phần xử lý lỗi trong `api/main.py`.
- **Giải thích rủi ro:** dùng `generate_content` với JSON schema của `Explanation`, rồi tự kiểm tra lại bằng Pydantic.
- **RAG:** đánh số tài liệu `[n]` trong prompt và tách các số `[n]` trong câu trả lời để ra danh sách nguồn, vì Gemini không có tính năng citation tài liệu như Claude.
- **Agent:** dùng automatic function calling của SDK (gọi thẳng các hàm Python làm tool) thay cho `tool_runner`.

Embedding (fastembed, chạy cục bộ), database, scoring và dashboard không đổi.

**Tech Stack:** `google-genai` (Python SDK của Gemini), Gemini Developer API (key lấy từ Google AI Studio), các phần còn lại giữ nguyên.

**Spec:** yêu cầu của người dùng ngày 15/12/2026: "lập plan viết lại dùng Gemini miễn phí". Quyết định đã chốt: **thay hẳn Claude, không giữ song song**. Bản Claude vẫn nằm trong git ở commit `c4f22c9`, gắn tag `claude-version`. Không có file spec riêng.

## Global Constraints

**Môi trường, key và model**
- Làm trên nhánh `feat/gemini` tạo từ `master`. Trước khi tạo nhánh, chạy `git tag claude-version c4f22c9`.
- Hai thay đổi đang chưa commit trên `master` phải được commit trước khi tạo nhánh. Đó là `pool_pre_ping=True` trong `src/db/database.ipynb` và điều kiện `LLM_DISABLED` trong `tests/test_explainer.ipynb`. Việc commit cần người dùng đồng ý.
- SDK: `google-genai`, pin đúng phiên bản pip cài được trong image Docker ở Task 1, ví dụ `google-genai==X.Y.Z`. Bỏ `anthropic` ở Task 4, không bỏ sớm hơn, vì agent vẫn import nó cho tới Task 3.
- Key: biến môi trường `GEMINI_API_KEY`, đặt trong `.env`. Không bao giờ commit `.env`, không in key ra log hay báo cáo.
- Model: `LLM_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")`. Giữ nguyên tên biến `LLM_MODEL` vì test đang dùng. Model phải thuộc gói free; Task 1 kiểm tra bằng key thật.

**Giới hạn khi gọi Gemini**
- Mọi lần gọi `client.models.generate_content` đều có `max_output_tokens=16000`.
- Lỗi Gemini là các lớp trong `LLM_ERRORS`, gồm `google.genai.errors.APIError` và lỗi mạng mà Task 1 đo được. Ở API, mọi lỗi trong `LLM_ERRORS` trả 503 kèm thông báo tiếng Việt. Explainer gặp lỗi này thì lùi về bản giải thích mẫu.

**Hành vi phải giữ nguyên**
- Không đổi kiểu dữ liệu trả về:
  - `explain_prediction` trả `{"prediction_id", "source": "llm"|"template"|"cached", "explanation", "problems"}`.
  - `answer_question` trả `{"answer", "sources": [{"n", "source", "title", "cited_text"}], "used_llm"}`.
  - `run_agent` trả `{"answer", "tool_calls": [{"name", "input"}], "stop_reason"}`.
  - Các route, giới hạn đầu vào và dashboard giữ nguyên.
- Khi không có key, hoặc `LLM_DISABLED=1`, `get_llm_client()` trả `None`:
  - explainer dùng bản mẫu;
  - RAG trả các đoạn trích;
  - agent trả 503 "Agent cần Gemini API (đặt GEMINI_API_KEY)."
- Quy tắc thuộc tính nhạy cảm giữ nguyên:
  - `BANNED_TERMS`, `check_explanation`, `AGENT_SYSTEM` và quyền của role chỉ đọc không đổi.
  - Dữ liệu gửi đi chỉ gồm feature, PD, hạng và đóng góp theo nhóm; không có tên, không có giới tính.

**Test và code**
- Test chỉ đụng DB `credit_test`. Mặc định test không gọi Gemini; test gọi thật nằm sau `RUN_LLM_TESTS=1`.
- Test chạy trong image Docker, vì `psycopg` trên máy host đang bị Windows Application Control chặn. Gọi lệnh dưới đây là **TEST_CMD**, chạy bằng PowerShell ở thư mục gốc:
  ```powershell
  docker run --rm --network defaultofcreditcardclients_default --env-file .env `
    -e TEST_DATABASE_URL=postgresql+psycopg://credit:credit@db:5432/credit_test `
    -e TEST_READONLY_DATABASE_URL=postgresql+psycopg://credit_reader:reader@db:5432/credit_test `
    -v "${PWD}:/src" -w /src credit-app python scripts/run_notebooks.py <notebook...>
  ```
  - Repo được mount vào `/src`, nên model fastembed đã nằm sẵn trong image ở `/app/.cache` vẫn dùng được.
  - Thêm `-e RUN_LLM_TESTS=1` khi muốn gọi Gemini thật.
  - Sau khi sửa `requirements.txt`, chạy `docker compose build` để image có `google-genai`.
- Code nằm trong `.ipynb`. Chỉ các entrypoint là `.py`: `api/*.py`, `dashboard/app.py`, `scripts/run_notebooks.py`.
- Commit kết thúc bằng `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Gói free bị giới hạn tốc độ (lỗi 429)** giữa vòng lặp agent hoặc lúc giải thích:
   - `/agent/chat` trả 503 "thử lại sau";
   - `/explain` trả bản mẫu, có lỗi ghi trong `problems`;
   - dashboard hiện cảnh báo.

   Test ở Task 1 (explainer) và Task 3 (API).
2. **Gemini trả JSON hỏng, bị chặn (không có candidate) hoặc dừng vì `MAX_TOKENS`:** explainer dùng bản mẫu, không lỗi 500. Test ở Task 1.
3. **Câu trả lời RAG không ghi `[n]` nào, hoặc ghi `[n]` ngoài khoảng `1..k`:** vẫn trả câu trả lời; nguồn chỉ gồm số hợp lệ, không trùng. Test ở Task 2.
4. **Lịch sử chat có lượt `assistant`:** phải đổi thành role `model`, vì Gemini không nhận `assistant`. Thứ tự các lượt giữ nguyên. Test ở Task 3.
5. **Câu hỏi ngoài tài liệu:** khi có hit nhưng tài liệu không trả lời được, Gemini phải trả đúng `NO_ANSWER_TEXT` theo system prompt. Chỉ kiểm chứng được bằng live test ở Task 2. Khi không có hit, code không gọi Gemini, và việc này đã có test.

---

### Task 1: Client Gemini, xử lý lỗi chung và explainer

**Files:**
- Modify: `requirements.txt` (thêm `google-genai==X.Y.Z`, chưa xoá `anthropic`), `src/llm/explainer.ipynb`, `api/main.py`, `.env.example`
- Test: `tests/test_explainer.ipynb`; `tests/test_agent.ipynb`, chỉ cell kiểm tra lỗi API. Handler mới không còn bắt lỗi Claude, nên trong cell đó `RaisingClient` phải ném `genai_errors.ServerError(503, …)` thay cho `anthropic.APIConnectionError`. Client vẫn giữ dạng `beta.messages.tool_runner` cho tới Task 3. Assert đổi thành `"Gemini API" in detail`.

**Interfaces:**
- Produces, tất cả trong `src/llm/explainer.ipynb` và được các notebook sau dùng:
  - `LLM_MODEL: str`
  - `LLM_ERRORS: tuple[type[Exception], ...]`
  - `REFUSAL_REASONS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "BLOCKED"}`
  - `finish_reason(resp) -> str`: trả `resp.candidates[0].finish_reason.name`; trả `"BLOCKED"` khi không có candidate hoặc candidate không có `finish_reason`.
  - `get_llm_client() -> google.genai.Client | None`: trả `None` khi `LLM_DISABLED=1` hoặc khi cả `GEMINI_API_KEY` lẫn `GOOGLE_API_KEY` đều trống; ngược lại trả `genai.Client()`. Bỏ hẳn cách kiểm tra bằng `_validate_headers` (hàm riêng của SDK Claude).
  - `explain_with_llm(facts, client) -> Explanation`, giữ tên và chữ ký cũ.
- `api/main.py`:
  - handler `llm_api_error` đăng ký cho từng lớp trong `S["LLM_ERRORS"]`, trả 503 `{"detail": "Gemini API đang lỗi, thử lại sau. (<TênLớp>)"}`;
  - câu 503 của agent đổi thành `"Agent cần Gemini API (đặt GEMINI_API_KEY)."`
- `.env.example`: hai dòng `GEMINI_API_KEY=` và `GEMINI_MODEL=gemini-flash-latest`, thay cho hai dòng `ANTHROPIC_*`.

- [ ] **Step 0 (người dùng làm): lấy key.**
  1. Vào Google AI Studio, chọn **Get API key** và tạo key.
  2. Thêm dòng `GEMINI_API_KEY=<key>` vào `.env`. Dòng `ANTHROPIC_API_KEY` cũ có thể xoá.

- [ ] **Step 1: Tạo nhánh và tag, cài SDK.**
  1. `git tag claude-version c4f22c9`
  2. `git checkout -b feat/gemini`
  3. Thêm `google-genai` vào `requirements.txt`. Để pip chọn bản mới nhất, rồi pin đúng số phiên bản đã cài.
  4. Chạy `docker compose build`.

  Expected: build xong, và `docker run --rm credit-app python -c "import google.genai, sys; print(google.genai.__version__)"` in ra phiên bản.

- [ ] **Step 2: Kiểm chứng giả định về SDK bằng key thật, rồi ghi kết quả vào report.**
  Chạy trong image, với `--env-file .env`:
  - **(a) Model:** `[m.name for m in genai.Client().models.list()]`. Xác nhận `GEMINI_MODEL` (mặc định `gemini-flash-latest`) có trong danh sách và gọi `generate_content` một câu ngắn thành công. Nếu không được, dừng lại và báo controller kèm danh sách các model "flash" có trong list.
  - **(b) Structured output:** `generate_content(..., config=GenerateContentConfig(response_mime_type="application/json", response_json_schema=Explanation.model_json_schema(), max_output_tokens=16000))` với một `facts` thật. Kết quả `Explanation.model_validate_json(resp.text)` phải đọc được.
  - **(c) Lỗi mạng:** `genai.Client(api_key="x", http_options=types.HttpOptions(base_url="http://localhost:9"))`, gọi `generate_content` và ghi lại lớp exception ném ra. Lấy lớp gốc hợp lý của nó (ví dụ `httpx.HTTPError`) làm phần tử thứ hai của `LLM_ERRORS`.
  - **(d) Tạo lỗi để test:** xác nhận cách tạo `google.genai.errors.ClientError` và `ServerError` cho test. Dạng mong đợi là `ClientError(429, {"error": {"code": 429, "message": "x", "status": "RESOURCE_EXHAUSTED"}})`; nếu SDK cài được dùng chữ ký khác thì ghi lại chữ ký đúng.

- [ ] **Step 3: Viết lại test cho client giả kiểu Gemini** trong `tests/test_explainer.ipynb`. Thêm `from google.genai import errors as genai_errors`, rồi thay `make_fake`:

```python
def make_fake(parsed=None, finish="STOP", text=None):
    def fake_gen(**kw):
        fake.calls += 1; fake.kw = kw
        body = text if text is not None else (parsed.model_dump_json() if parsed else None)
        return SimpleNamespace(text=body, candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name=finish))])
    fake = SimpleNamespace(models=SimpleNamespace(generate_content=fake_gen), calls=0)
    return fake
```

  Giữ các assert cũ: `ok`/`cached`, lộ PD → mẫu, `None` → mẫu, `LookupError`, và nhánh `RUN_LLM_TESTS`. Sửa và thêm như sau:

```python
assert explain_prediction(engine, pid2, make_fake(finish="SAFETY"))["source"] == "template"            # bị chặn
blocked = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kw: SimpleNamespace(text=None, candidates=[])))
assert explain_prediction(engine, score_client(engine, 9).prediction_id, blocked)["source"] == "template"
assert explain_prediction(engine, score_client(engine, 10).prediction_id, make_fake(text="{"))["source"] == "template"  # JSON hỏng
mt = make_fake(parsed=good, finish="MAX_TOKENS")
assert explain_prediction(engine, score_client(engine, 11).prediction_id, mt)["source"] == "template"
boom = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kw: (_ for _ in ()).throw(
    genai_errors.ClientError(429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}}))))
r = explain_prediction(engine, pid6, boom); assert r["source"] == "template" and "ClientError" in r["problems"][0]
fn = make_fake(parsed=None)
assert explain_prediction(engine, pid7, fn)["source"] == "template"
assert fn.kw["model"] == LLM_MODEL and fn.kw["config"].max_output_tokens == 16000 and fn.kw["config"].system_instruction == EXPLAINER_SYSTEM
saved = {k: os.environ.pop(k, None) for k in ("LLM_DISABLED", "GEMINI_API_KEY", "GOOGLE_API_KEY")}
try:
    assert get_llm_client() is None          # không có key
finally:
    os.environ.update({k: v for k, v in saved.items() if v is not None})
```

  Mỗi lần gọi `score_client(engine, n)` dùng một `n` khác nhau, vì một dự đoán đã giải thích sẽ trả `cached`.

- [ ] **Step 4: Chạy test để thấy fail.**

  Run: `TEST_CMD tests/test_explainer.ipynb`

  Expected: FAIL. Code vẫn gọi `client.messages.parse`, nên client giả không có thuộc tính `messages`.

- [ ] **Step 5: Code `src/llm/explainer.ipynb`.**
  - `explain_with_llm` gọi:
    ```python
    client.models.generate_content(
        model=LLM_MODEL,
        contents=json.dumps(facts, ensure_ascii=False, sort_keys=True),
        config=types.GenerateContentConfig(
            system_instruction=EXPLAINER_SYSTEM,
            response_mime_type="application/json",
            response_json_schema=Explanation.model_json_schema(),
            max_output_tokens=16000))
    ```
  - Nếu `finish_reason(resp) in REFUSAL_REASONS | {"MAX_TOKENS"}`, hoặc `not resp.text`, thì ném `ExplainerError`.
  - Ngược lại trả `Explanation.model_validate_json(resp.text)`.
  - `explain_prediction` bắt `(*LLM_ERRORS, ExplainerError, ValidationError)`.
  - Bỏ `import anthropic`.

  Sửa `api/main.py`:
  - `import anthropic` đổi thành dùng `S["LLM_ERRORS"]`;
  - đăng ký handler 503 cho từng lớp lỗi;
  - đổi câu 503 của agent.

  Sửa `.env.example`.

- [ ] **Step 6: Chạy test.**

  Run:
  - `TEST_CMD tests/test_explainer.ipynb tests/test_api_scoring.ipynb tests/test_agent.ipynb`
  - thêm `-e RUN_LLM_TESTS=1` rồi chạy `tests/test_explainer.ipynb`.

  Expected: cả hai `OK`. Đọc một lời giải thích thật trong report để kiểm tra giọng văn tiếng Việt.

- [ ] **Step 7: Commit:** `feat: Gemini client and explainer`.

---

### Task 2: Trợ lý RAG trên Gemini

**Files:**
- Modify: `src/rag/assistant.ipynb`
- Test: `tests/test_rag_assistant.ipynb`

**Interfaces:**
- Consumes: `LLM_MODEL`, `finish_reason`, `REFUSAL_REASONS` (Task 1), `search` (giữ nguyên).
- Produces: `answer_question(engine, question, client, k=5, min_score=0.35, embed_fn=embed) -> dict`, chữ ký và kiểu trả về giữ nguyên.

- [ ] **Step 1: Sửa test.** Thay `CountingClient` bằng `make_rag_fake`:

```python
def make_rag_fake(text, finish="STOP"):
    def fake_gen(**kw):
        fake.calls += 1; fake.kw = kw
        return SimpleNamespace(text=text, candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name=finish))])
    fake = SimpleNamespace(models=SimpleNamespace(generate_content=fake_gen), calls=0)
    return fake
fake_client = counting_client = make_rag_fake("Hạng 4 cần liên hệ chủ động [1]. Xem thêm [1][9].")
```

```python
hits = search(engine, "hạng 4 rất cao hành động", k=5, min_score=0.0, embed_fn=fake_embed)
r = answer_question(engine, "hạng 4 rất cao hành động", fake_client, min_score=0.0, embed_fn=fake_embed)
assert r["used_llm"] and "[1]" in r["answer"]
assert r["sources"] == [{"n": 1, "source": hits[0]["source"], "title": hits[0]["title"], "cited_text": hits[0]["content"]}]  # [9] ngoài khoảng bị bỏ, [1] không trùng
assert hits[0]["source"] == "chinh_sach_hang_rui_ro.md"
kw = fake_client.kw
assert kw["model"] == LLM_MODEL and kw["config"].max_output_tokens == 16000 and kw["config"].system_instruction == RAG_SYSTEM
assert all(f"[{i}]" in kw["contents"] for i in range(1, 6)) and "hạng 4 rất cao hành động" in kw["contents"]
nocite = answer_question(engine, "hạng 4", make_rag_fake("Hạng 4 cần liên hệ."), min_score=0.0, embed_fn=fake_embed)
assert nocite["used_llm"] and nocite["sources"] == []
blocked = make_rag_fake(None, finish="SAFETY")
assert answer_question(engine, "hạng 4", blocked, min_score=0.0, embed_fn=fake_embed)["answer"] == NO_ANSWER_TEXT
```

  Giữ nguyên ba nhóm assert sau:
  - kho rỗng: `NO_ANSWER_TEXT`, `calls == 0`;
  - `client=None`: trả các trích đoạn;
  - các kiểm tra 422 và eval truy xuất.

  Trong nhánh `RUN_LLM_TESTS`:
  - giữ assert cho câu trong phạm vi;
  - với mỗi câu ngoài phạm vi, assert `a == NO_ANSWER_TEXT` (không còn chấp nhận câu diễn đạt tương đương);
  - gọi `time.sleep(int(os.environ.get("LIVE_PAUSE", "10")))` giữa các lần gọi thật, vì gói free giới hạn số lần gọi mỗi phút.

- [ ] **Step 2: Chạy test để thấy fail.** `TEST_CMD tests/test_rag_assistant.ipynb`. Expected: FAIL, vì code vẫn gọi `client.messages.create`.

- [ ] **Step 3: Code `answer_question`.**
  - Phần có hit gửi:
    - `contents = "\n\n".join(f"[{i}] {h['source']} – {h['title']}\n{h['content']}" for i, h in enumerate(hits, 1)) + f"\n\nCâu hỏi: {question}"`
    - `config=types.GenerateContentConfig(system_instruction=RAG_SYSTEM, max_output_tokens=16000)`
  - `RAG_SYSTEM` thêm hai câu:
    - "Sau mỗi ý lấy từ tài liệu, ghi số tài liệu trong ngoặc vuông, ví dụ [1]."
    - "Nếu tài liệu không có thông tin để trả lời, trả lời đúng một câu: " + `NO_ANSWER_TEXT`.
  - Nếu `finish_reason(resp) in REFUSAL_REASONS` hoặc `not resp.text`, trả `NO_ANSWER_TEXT` với `used_llm=True` và không có nguồn.
  - Nguồn: lấy các số trong `re.findall(r"\[(\d+)\]", answer)` thuộc khoảng `1..len(hits)`, bỏ trùng, giữ thứ tự xuất hiện. `cited_text` là `hits[n-1]["content"]`.

- [ ] **Step 4: Chạy test**, gồm một lần có `-e RUN_LLM_TESTS=1`. Expected: `OK - test_rag_assistant` cả hai lần.

- [ ] **Step 5: Commit:** `feat: RAG assistant on Gemini with numbered citations`.

---

### Task 3: Agent dùng automatic function calling của Gemini

**Files:**
- Modify: `src/agent/agent.ipynb`, `api/main.py` (chỉ khi Task 1 còn sót gì)
- Test: `tests/test_agent.ipynb`

**Interfaces:**
- Consumes: `LLM_MODEL`, `LLM_ERRORS`, `finish_reason`, `REFUSAL_REASONS` (Task 1); các `tool_*` trong `src/agent/tools` (giữ nguyên).
- Produces:
  - `build_tools(engine, reader_engine, client) -> list[Callable]` trả năm hàm Python thường (closure), tên hàm theo `AGENT_TOOL_NAMES`.
    - Mỗi hàm có type hint, và docstring giữ nguyên nội dung hiện tại. SDK dùng docstring làm mô tả tool.
    - Mỗi hàm vẫn bọc logic trong `_safe`.
    - Bỏ `@beta_tool` và `from anthropic import beta_tool`.
  - `run_agent(engine, reader_engine, client, message, history=None) -> dict`, giữ nguyên chữ ký và kiểu trả về.

- [ ] **Step 1: Sửa test.** Client giả có `models.generate_content(**kw)`, ghi lại `kw` và trả một response định sẵn. Hàm dựng response cho test:

```python
def part(text=None, call=None):
    return SimpleNamespace(text=text, function_call=SimpleNamespace(name=call[0], args=call[1]) if call else None)
def resp(text, finish="STOP", history=(), parts=()):
    return SimpleNamespace(text=text, automatic_function_calling_history=list(history),
                           candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name=finish), content=SimpleNamespace(parts=list(parts)))])
used = [SimpleNamespace(role="user", parts=[part("Đánh giá khách 2")]),
        SimpleNamespace(role="model", parts=[part(call=("score_client", {"client_id": 2}))]),
        SimpleNamespace(role="user", parts=[part()])]
fake = FakeAgentClient(resp("Khách 2 thuộc hạng 4 - Rất cao.", history=used))
history = [{"role": "user", "content": "Chào"}, {"role": "assistant", "content": "Chào anh/chị."}]
r = run_agent(engine, reader_engine, fake, "Đánh giá khách 2", history)
assert r == {"answer": "Khách 2 thuộc hạng 4 - Rất cao.", "stop_reason": "STOP",
             "tool_calls": [{"name": "score_client", "input": {"client_id": 2}}]}, r
kw, cfg = fake.kw, fake.kw["config"]
assert kw["model"] == LLM_MODEL and cfg.max_output_tokens == 16000 and cfg.system_instruction == AGENT_SYSTEM
assert cfg.automatic_function_calling.maximum_remote_calls == AGENT_MAX_ITERATIONS == 8
assert sorted(f.__name__ for f in cfg.tools) == sorted(AGENT_TOOL_NAMES)
assert [c.role for c in kw["contents"]] == ["user", "model", "user"] and kw["contents"][-1].parts[0].text == "Đánh giá khách 2"
for finish in ("SAFETY", "BLOCKED"):
    rf = run_agent(engine, reader_engine, FakeAgentClient(resp(None, finish=finish)), "x")
    assert rf == {"answer": "Yêu cầu này không được xử lý.", "tool_calls": [], "stop_reason": finish}
loop = FakeAgentClient(resp(None, parts=[part(call=("score_client", {"client_id": 2}))]))   # hết lượt gọi khi model vẫn muốn gọi tool
assert run_agent(engine, reader_engine, loop, "x")["answer"] == f"Agent chưa đưa ra được kết luận sau {AGENT_MAX_ITERATIONS} bước; hãy hỏi cụ thể hơn."
```

  Thêm hai thay đổi:
  - **Cell gọi tool trực tiếp:** đổi `by_name[...].call({...})` thành gọi hàm, ví dụ `by_name["get_client"](999999)`, `by_name["run_sql"]("delete from clients")`, và lấy tên bằng `t.__name__`. Giữ nguyên mọi assert về nội dung.
  - **Cell kiểm tra lỗi API:** `RaisingClient.models.generate_content` ném `genai_errors.ServerError(503, {...})` theo chữ ký đã ghi ở Task 1 Step 2(d). Assert `/agent/chat` trả 503 và `"Gemini API" in detail`. Thêm một ca 429: `ClientError(429, …)` cũng phải trả 503.

  Nhánh `RUN_LLM_TESTS` giữ bốn câu hỏi thật, và `time.sleep(LIVE_PAUSE)` giữa các câu.

- [ ] **Step 2: Chạy test để thấy fail.** `TEST_CMD tests/test_agent.ipynb`. Expected: FAIL, vì code vẫn gọi `client.beta.messages.tool_runner`.

- [ ] **Step 3: Code `run_agent`.**
  - **`contents`:** mỗi lượt trong `history` thành `types.Content(role="model" if t["role"] == "assistant" else "user", parts=[types.Part(text=t["content"])])`, cuối danh sách là lượt `user` chứa `message`.
  - **Gọi Gemini:**
    ```python
    client.models.generate_content(
        model=LLM_MODEL, contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=AGENT_SYSTEM,
            tools=build_tools(engine, reader_engine, client),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(maximum_remote_calls=AGENT_MAX_ITERATIONS),
            max_output_tokens=16000))
    ```
  - **`tool_calls`:** lấy từ `resp.automatic_function_calling_history` các part có `function_call` nằm trong content role `"model"`, dạng `{"name": fc.name, "input": dict(fc.args or {})}`.
  - **`stop_reason`:** `finish_reason(resp)`.
  - **`answer`:**
    - `"Yêu cầu này không được xử lý."` nếu `stop_reason in REFUSAL_REASONS`;
    - ngược lại là `resp.text or ""`;
    - nếu rỗng thì dùng câu fallback về `AGENT_MAX_ITERATIONS` như hiện tại.

- [ ] **Step 4: Chạy test**, gồm một lần có `-e RUN_LLM_TESTS=1`. Expected: `OK - test_agent` cả hai lần.

- [ ] **Step 5: Commit:** `feat: credit risk agent on Gemini function calling`.

---

### Task 4: Gỡ Claude, cập nhật tài liệu, chạy lại Docker và demo

**Files:**
- Modify: `requirements.txt` (xoá `anthropic`), `README.md` (mục "Hệ thống AI"), `tests/test_demo_e2e.ipynb` (đổi chú thích `ANTHROPIC_API_KEY` thành `GEMINI_API_KEY`)

- [ ] **Step 1: Tìm chỗ còn sót.** `git grep -n -i "anthropic\|claude" -- src api tests dashboard README.md requirements.txt .env.example docker-compose.yml Dockerfile`.

  Expected: chỉ còn dòng `anthropic==` trong `requirements.txt`. Xoá dòng đó rồi chạy `docker compose build`.

- [ ] **Step 2: Cập nhật README.**
  - Sơ đồ kiến trúc: đổi "Claude API" thành "Gemini API".
  - Cách lấy key: Google AI Studio → **Get API key** → điền `GEMINI_API_KEY=` vào `.env`.
  - Đổi model bằng `GEMINI_MODEL` (mặc định `gemini-flash-latest`).
  - **Giới hạn gói free:** giới hạn số lần gọi mỗi phút và mỗi ngày theo từng project. Mỗi lượt agent có thể gọi tới 9 lần, nên dễ gặp 429. Khi đó API trả 503 "thử lại sau".
  - **Dữ liệu gửi sang Gemini:** liệt kê như bản cũ. Thêm một câu: điều khoản dữ liệu của gói không trả phí có thể khác gói trả phí, cần đọc trước khi dùng với dữ liệu thật.
  - Có thể quay lại bản Claude bằng tag `claude-version`.
  - Bỏ dòng `ant auth login`.

- [ ] **Step 3: Chạy toàn bộ test.**
  - `TEST_CMD tests/test_*.ipynb`. Expected: cả 11 notebook `OK`.
  - Chạy lại ba notebook LLM với `-e RUN_LLM_TESTS=1`. Expected: `OK`.

- [ ] **Step 4: Chạy lại stack và e2e.**
  1. `docker compose up -d --build`.
  2. Chạy `test_demo_e2e` trong mạng compose với `DEMO_API_URL=http://api:8000`. Expected: `OK`.
  3. Gọi trực tiếp, mỗi lệnh ghi lại status và một đoạn trích:
     - `POST http://localhost:8000/clients/2/score`, rồi `POST /predictions/{id}/explain`. Expected: `source == "llm"`.
     - `POST /kb/ask` với câu "Khách hạng 3 cần xử lý thế nào?". Expected: `used_llm == true` và có `sources`.
     - `POST /agent/chat` với câu "Khách 2 rủi ro thế nào, cần làm gì, theo tài liệu nào?". Expected: 200, và `tool_calls` có `score_client`.

- [ ] **Step 5 (người dùng làm): demo bằng tay trên http://localhost:8501**, theo kịch bản 3 bước trong README. Kiểm tra giọng văn tiếng Việt và nhãn nguồn `llm`.

- [ ] **Step 6: Commit:** `chore: remove Claude, document Gemini setup`.
