# Tableau + AI Chat POC

Tableau 대시보드와 AI 채팅을 결합한 POC(Proof of Concept) 프로젝트입니다.

사용자가 자연어로 질문하면 AI가 의도를 파악하고, Tableau 대시보드의 필터/뷰를 변경합니다.

현재는 **Mock Mode**로 동작합니다 (실제 Tableau/LLM 연결 없음).

---

## 화면 구성

```
┌─────────────────────────────────────────────────────────┐
│               Tableau + AI Chat POC  [MVP · Mock]        │
├──────────────────────────────┬──────────────────────────┤
│                              │                          │
│   Tableau Dashboard          │   AI Chat Panel          │
│   (Embedding API 예정)        │   - 질문 입력창           │
│                              │   - AI 응답 표시           │
│   [Active Filter 표시]        │   - Intent 메타데이터     │
│                              │                          │
└──────────────────────────────┴──────────────────────────┘
```

---

## 프로젝트 구조

```
tableau-ax-project/
├── README.md
├── backend/                         # FastAPI 백엔드
│   ├── .env.example
│   ├── requirements.txt
│   └── app/
│       ├── main.py                  # FastAPI 앱, CORS, 라우터 등록
│       ├── models/
│       │   └── chat.py              # Pydantic 요청/응답 모델
│       └── routers/
│           └── chat.py              # POST /api/chat, 의도 감지 로직
└── frontend/                        # Next.js 프론트엔드
    ├── .env.local.example
    ├── package.json
    ├── tailwind.config.ts
    └── src/
        ├── app/
        │   ├── layout.tsx
        │   ├── page.tsx             # 메인 레이아웃 (좌우 패널)
        │   └── globals.css
        ├── components/
        │   ├── Header.tsx           # 상단 헤더
        │   ├── TableauPanel.tsx     # 좌측 대시보드 영역
        │   └── ChatPanel.tsx        # 우측 AI 채팅 패널
        └── lib/
            └── api.ts               # 백엔드 API 클라이언트
```

---

## 사전 요구사항

| 도구 | 버전 |
|------|------|
| Node.js | 18 이상 |
| Python | 3.10 이상 |
| npm | 9 이상 |

---

## 실행 방법

### 1. 백엔드 (FastAPI)

```bash
# 1) backend 폴더로 이동
cd backend

# 2) 가상환경 생성 및 활성화
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# 3) 패키지 설치
pip install -r requirements.txt

# 4) 환경변수 파일 설정
cp .env.example .env
# .env 파일을 편집해 필요한 값을 채워주세요 (기본값으로도 실행 가능)

# 5) 서버 실행
uvicorn app.main:app --reload --port 8000
```

백엔드 실행 확인:
- 헬스 체크: http://localhost:8000/health
- API 문서 (Swagger): http://localhost:8000/docs
- API 문서 (ReDoc): http://localhost:8000/redoc

---

### 2. 프론트엔드 (Next.js)

새 터미널을 열고:

```bash
# 1) frontend 폴더로 이동
cd frontend

# 2) 패키지 설치
npm install

# 3) 환경변수 파일 설정
cp .env.local.example .env.local
# NEXT_PUBLIC_API_URL=http://localhost:8000 (기본값)

# 4) 개발 서버 실행
npm run dev
```

프론트엔드 접속: http://localhost:3000

---

## API 명세

### GET /health
서버 상태 확인

**응답:**
```json
{ "status": "ok", "version": "0.1.0" }
```

---

### POST /api/chat
자연어 질문을 받아 의도와 필터 명령을 반환

**요청 Body:**
```json
{
  "question": "서부 지역 매출을 보여줘",
  "session_id": "optional-session-id"
}
```

**응답:**
```json
{
  "intent": "filter_by_region",
  "filter_instruction": {
    "field": "Region",
    "value": "West",
    "action": "filter"
  },
  "answer": "서부 지역(West)으로 필터링했습니다.",
  "session_id": "mock-session-001"
}
```

**지원하는 키워드 (Mock Mode):**

| 질문 예시 | Intent | Filter |
|----------|--------|--------|
| "서부 지역 보여줘" | filter_by_region | Region = West |
| "동부 데이터" | filter_by_region | Region = East |
| "기술 카테고리" | filter_by_category | Category = Technology |
| "시간별 추세" | show_trend | View = TimeSeries |
| "전체 매출" | show_summary | (없음) |
| "초기화" | reset_filters | All = * |

---

## 다음 단계 (Next Steps)

### Phase 2: Tableau Embedding API 연동

1. `frontend/src/components/TableauPanel.tsx` 수정
2. Tableau Embedding API v3 스크립트 로드 (`next.config.ts`에 script 추가)
3. `<tableau-viz>` 커스텀 엘리먼트로 placeholder 교체
4. `filterInstruction` prop을 받아 `viz.getWorkbook().activeSheet.applyFilterAsync()` 호출
5. `.env.local`에 `NEXT_PUBLIC_TABLEAU_VIEW_URL` 설정

```tsx
// TableauPanel.tsx - 연동 후 예시
useEffect(() => {
  if (!vizRef.current || !filterInstruction) return;
  const sheet = vizRef.current.getWorkbook().getActiveSheet();
  sheet.applyFilterAsync(
    filterInstruction.field,
    [String(filterInstruction.value)],
    FilterUpdateType.Replace
  );
}, [filterInstruction]);
```

---

### Phase 3: LLM API 연동

1. `backend/app/routers/chat.py`의 `detect_mock_intent()` 함수를 LLM 호출로 교체
2. OpenAI / Anthropic SDK 설치
3. System prompt에 Tableau 필드 스키마 정의 (어떤 dimension/measure가 있는지)
4. LLM 응답을 `FilterInstruction` 모델로 파싱 (function calling / structured output 활용)
5. `.env`에 API 키 설정

```python
# routers/chat.py - LLM 연동 예시 (OpenAI)
from openai import AsyncOpenAI

client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

async def detect_intent_with_llm(question: str):
    response = await client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": TABLEAU_SCHEMA_PROMPT},
            {"role": "user", "content": question},
        ],
        response_format={"type": "json_object"},
    )
    return parse_llm_response(response)
```

---

## 개발 참고

- 백엔드 API 문서는 서버 실행 후 `/docs`에서 자동 생성됩니다.
- 프론트엔드 `.env.local`이 없으면 `http://localhost:8000`을 기본값으로 사용합니다.
- CORS는 `http://localhost:3000`만 허용합니다. 다른 포트 사용 시 `backend/.env`의 `ALLOWED_ORIGINS` 수정이 필요합니다.
