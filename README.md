# kakaomap-mcp

> ⚠️ **먼저 읽어 주세요.** 상세·후기·사진·순위 도구(`place_detail`·`place_reviews`·`place_photos`·`area_ranking`, 검색의 별점 거르기)는 카카오맵 웹페이지가 쓰는 공개되지 않은 주소(`place.map.kakao.com`)를 부릅니다. 카카오가 공개한 API가 아니고, 그 주소의 robots.txt는 자동 수집을 막고 있으며(`Disallow: /`), 카카오 통합서비스약관 제12조는 서비스 정보를 복제·배포하거나 역설계하는 일을 금합니다. 이 기능은 기본으로 켜져 있지만 **켜고 쓰는 판단과 책임은 설치한 사람에게 있습니다.** 원하지 않으면 `KAKAOMAP_ENABLE_PLACE_DETAIL=0`으로 끄세요(공식 API 도구만 남습니다). 카카오가 막거나(403) 요청하면 바로 끄세요. 이 서버는 응답을 저장하지 않고 매번 조회하며, 후기·사진 작성자 정보(닉네임·프로필·작성자 ID)는 내보내지 않고, 하루 호출 수를 제한합니다. 카카오 REST API 키는 각자 발급해 쓰고, 이 서버로 다른 사람에게 서비스하지 마세요(카카오 운영정책 제5조 30호). 이 저장소는 카카오와 관계없습니다.
>
> ⚠️ **Read first.** The detail / review / photo / ranking tools call an undocumented endpoint used by the Kakao Map web page (`place.map.kakao.com`). It is not a public Kakao API, its robots.txt disallows crawling, and Kakao's terms (Art. 12) forbid copying, redistributing or reverse-engineering service data. The feature is on by default, but **whether to use it is your decision and your responsibility.** Turn it off with `KAKAOMAP_ENABLE_PLACE_DETAIL=0` (official-API tools remain). Turn it off at once if Kakao blocks you (403) or asks. The server stores no responses, never returns reviewer/uploader identity, and caps daily calls. Use your own Kakao REST API key and do not run this as a service for others. This project is not affiliated with Kakao.

카카오맵 MCP 서버입니다. Claude(Desktop·Code·claude.ai) 같은 MCP 클라이언트에서 카카오맵 장소를 찾고, **별점·후기 수**·영업시간·메뉴·주차·병원 정보·후기 원문·사진까지 보고, 길찾기(자동차·대중교통·도보·자전거)와 여러 사람의 약속 장소 비교, 주소↔좌표, 다음 블로그·카페 검색, 지도 그림을 씁니다. 모든 도구는 읽기만 합니다.

## 도구

| 도구 | 하는 일 | 쓰는 것 |
|---|---|---|
| `status` | 키가 있는지(값은 안 보임), 상세 데이터 켜짐 여부, API마다 오늘 쓴 수·남은 무료량·멈춘 API | 서버 |
| `place_search` | 키워드 검색 + 별점·후기 수·블로그 후기 수·지금 영업 여부. `min_rating`·`min_review_count`로 거르고 `sort_by`(정확도·거리·별점·후기 수)로 줄 세움 | 공식 + 상세 |
| `category_search` | 좌표 주변을 분류로 찾기(음식점·카페·병원·약국·관광명소·숙박·주차장 등 18개), 거르기·정렬 같음 | 공식 + 상세 |
| `area_ranking` | 지역 인기 장소 20곳을 별점·후기 수·순위 변화·급상승째(한식·카페·관광지·돈가스 등) | 상세 |
| `place_detail` | 장소 하나의 모든 정보: 별점·강점, 영업시간(일주일·기간별), 메뉴, 편의시설·주차·입장 정보, 지하철역·출구, 붐비는 시간, 수상·인증, 카카오 AI 요약, 병원 심평원 자료·응급실, 쿠폰, 출입구, 테마 | 상세 |
| `place_reviews` | 후기 원문 한 쪽씩(카카오맵 별점 후기·블로그 후기), 유용한 순·최신 순, 후기 요약과 읽은 후기의 별점 분포. 작성자 정보는 주지 않음 | 상세 |
| `place_photos` | 사진 목록(주소·종류·날짜), 종류별 수. 올린 사람 정보는 주지 않음 | 상세 |
| `route` | 길찾기: 자동차(택시비·통행료, 경유지 30곳, 미래 출발 시각), 대중교통(노선·환승·요금), 도보·자전거 | 공식 |
| `meeting_point` | 여러 사람 출발지 → 후보 장소마다 사람별 시간·요금, 가장 오래 걸리는 사람 시간순. 후보를 검색어로 찾고 별점으로 거를 수도 있음 | 공식 (+ 상세) |
| `geocode` | 주소·지명 → 좌표·우편번호·행정코드, 좌표 → 주소·행정동/법정동 | 공식 |
| `web_search` | 다음 블로그·카페·웹·동영상·이미지 검색. 장소 ID를 주면 장소 이름 + 동 이름으로 찾음 | 공식 |
| `map_image` | 장소 몇 곳(5곳까지)을 마커로 찍은 지도 PNG | 공식 |

- **공식**: 카카오 REST API 키로 부르는 공개 API(로컬·카카오맵 길찾기·카카오모빌리티 길찾기·정적 지도·다음 검색).
- **상세**: 키 없이 부르는 비공식 `place.map.kakao.com`(맨 위 경고). 끄면(`KAKAOMAP_ENABLE_PLACE_DETAIL=0`) 이 도구들은 안내 문구를 돌려주고, 검색은 별점 없이 공식 결과만 줍니다.
- 장소를 받는 인자는 **장소 ID·카카오맵 장소 링크·주소·지명·좌표**(`경도,위도` 또는 `위도,경도`) 아무거나 됩니다.

## 이렇게 써 보세요

Claude에게 이렇게 말하면 이 도구들이 이렇게 불립니다. 장소 이름은 예입니다.

| # | 이렇게 말하면 | 불리는 도구 | 받는 결과 | 상세를 끄면 빠지는 것 |
|---|---|---|---|---|
| 1 | "강남역 근처 별점 4점 넘고 후기 100개 넘는 한식집 골라 줘, 블로그 평도" | `area_ranking`(한식) 또는 `category_search`(FD6, `min_rating` 4.0, `min_review_count` 100, 별점순) → `web_search`(blog) | 별점·후기 수·지금 영업 여부가 붙은 목록, 곳마다 최근 블로그 글 | 별점·후기 수 거르기·정렬, 영업 여부 |
| 2 | "나는 홍대, 친구는 잠실이랑 판교야. 셋 다 대중교통으로 덜 걸리는 별점 좋은 카페" | `meeting_point`(transit, `candidate_query` 카페, 별점 거르기) → `map_image` | 후보마다 사람별 시간·요금·별점, 가장 오래 걸리는 사람 시간순, 지도 | 후보 별점 |
| 3 | "회사에서 집까지 지금 대중교통으로 얼마나 걸려? 요금은?" | `route`(transit) | 노선 이름·갈아타는 곳·시간·요금·카카오맵 길찾기 링크 | 없음 |
| 4 | "내일 아침 8시에 집에서 인천공항까지 차로 가면 몇 분이고 택시비는?" | `route`(car, `depart_at`) | 그 시각 기준 거리·시간·택시비·통행료 | 없음 |
| 5 | "경주 하루 코스 짜 줘: 불국사, 석굴암, 첨성대, 황리단길" | `place_search` → `place_detail`(영업시간·입장 정보·기간별 운영 시간) → `route`(car, 경유지) → `map_image` | 순서별 시간·거리·통행료, 곳마다 여는 시간·유료입장·예약 여부, 지도 | 영업시간·입장 정보 |
| 6 | "○○식당 요즘 평판 어때?" | `place_search` → `place_reviews`(최신순) → `web_search`(blog·cafe 최신순) | 별점·강점 통계·최근 후기 원문(작성자 정보 없음)·블로그·카페 글 | 카카오맵 별점·후기 원문 |
| 7 | "지금 문 연 근처 소아과랑 약국, 걸어서 몇 분이야?" | `category_search`(HP8·PM9) → `place_detail`(영업시간, 병원 심평원 자료) → `route`(walk) | 지금 영업 중인 곳, 진료과별 의사 수·응급실, 도보 분 | 지금 영업 여부·심평원 자료 |
| 8 | "홍대입구 근처 주차 되는 밥집, 아니면 근처 공영주차장" | `category_search`(FD6) → `place_detail`(편의시설·주차) → 없으면 `category_search`(PK6) → `route`(walk) | 주차 가능한 식당, 아니면 주차장과 도보 분 | 식당 자체의 주차 가능 여부 |
| 9 | "이사 갈 집 후보 세 곳에서 회사까지 출근 시간 비교해 줘" | `meeting_point` 또는 `route` 여러 번 | 집마다 차·대중교통 시간·요금 표 | 없음 |
| 10 | "여의도에서 반포까지 한강 따라 자전거로 가면? 걸으면?" | `route`(bicycle) → `route`(walk) | 거리·시간·단계 안내 | 없음 |
| 11 | "이 좌표 무슨 동이야? 이 주소 우편번호랑 도로명 알려 줘" | `geocode`(양방향) | 동 이름과 코드, 지번·도로명 주소, 우편번호 | 없음 |

## 카카오 키 받기 (각자 발급)

1. [카카오 디벨로퍼스](https://developers.kakao.com)에 카카오 계정으로 로그인하고 **앱 → 앱 생성**을 누릅니다. 앱 이름(예: `my-map-mcp`), 회사명(개인이면 아무 이름), 카테고리(지도/내비게이션)를 넣고 운영정책 동의에 체크한 뒤 저장합니다. 앱 이름에 `kakao`·`카카오`가 들어가면 "운영정책에 따라 사용할 수 없는 앱 이름"으로 거절됩니다.
2. 만든 앱에서 **제품 설정 → 카카오맵 → 사용 설정**을 **ON**으로 켭니다. "카카오맵 API를 활성화 하시겠습니까?" 창에서 "위 내용을 확인했습니다"에 체크하고 확인을 누르면, 화면에 "이 앱은 일간 무료 쿼터를 제공받고 있습니다"가 보입니다. 무료 사용량은 **개발자 계정마다 카카오맵을 처음 켠 앱 하나에만** 붙습니다. 이미 카카오맵을 켠 앱이 있으면 새 앱을 만들지 말고 그 앱의 키를 쓰세요(새 앱은 무료량이 없어 유료 설정이 필요합니다).
3. 왼쪽 **앱 → 플랫폼 키**(주소 `https://developers.kakao.com/console/app/<앱 ID>/config/platform-key`)의 **REST API 키**에서 키(16진수 32자)를 복사합니다. 같은 화면에서 **호출 허용 IP 주소**에 서버의 공인 IP를 넣어 두면, 키가 새어도 다른 곳에서 못 씁니다(권함).
4. 키를 서버에 넣습니다. 값은 저장소에 넣지 말고 `.env`나 비밀 파일에 둡니다.

   ```sh
   cp .env.example .env
   # .env 에서 KAKAO_REST_API_KEY= 뒤에 키를 넣는다
   ```

   Docker라면 파일 하나에 키만 넣고 `KAKAO_REST_API_KEY_FILE=/run/secrets/kakao_rest_api_key`로 가리킵니다.

- **카카오모빌리티 길찾기**(자동차·다중 경유지·다중 출발지/목적지·미래 운행)도 **같은 REST API 키**를 씁니다. 따로 가입하지 않아도 됩니다.
- 키가 되는지는 `status` 도구나 아래 명령으로 봅니다(200이면 됨). 401이면 카카오맵 사용 설정이 꺼져 있거나 호출 허용 IP에 서버가 없는 것입니다.

  ```sh
  curl -s -o /dev/null -w '%{http_code}\n' -H "Authorization: KakaoAK $KAKAO_REST_API_KEY" "https://dapi.kakao.com/v2/local/search/keyword.json?query=%EC%84%9C%EC%9A%B8%EC%97%AD&size=1"
  ```

## 무료 한도 (돈이 나가지 않게)

공식 API는 하루·한 달 무료량을 넘으면 건당 요금이 붙습니다. 이 서버는 API마다 그날 부른 수를 세어 **무료량의 95%에 닿으면 그 API를 한국 시각 자정까지 부르지 않고** "오늘 무료 한도에 닿음"을 돌려줍니다. 여러 번 부르는 도구(`meeting_point`, 별점 거르기)는 부르기 전에 필요한 수를 세어 모자라면 아예 부르지 않습니다. 카카오가 한도 초과를 알려 와도 그날 멈춥니다.

| API | 하루 무료량 | 넘으면 (참고) |
|---|---|---|
| 키워드·카테고리 검색 | 100,000씩 | 건당 2원 |
| 주소→좌표·좌표→주소·좌표→행정구역·좌표계 변환 | 100,000씩 | 건당 0.5원 |
| 대중교통·도보·자전거 길찾기 | 1,000씩 | 건당 10원 |
| 정적 지도 | 1,000 | 건당 2원 |
| 자동차 길찾기 | 10,000 | 건당 8원 |
| 다중 경유지 | 5,000 | 건당 16원 |
| 다중 출발지 | 1,000 | - |
| 다중 목적지 | 1,000 | 건당 20원 |
| 미래 운행 | 5,000 | 건당 8원 |
| 다음 블로그·카페·웹·동영상·이미지 검색 | 30,000씩 | - |

- 한 달 합계 3,000,000건도 같은 식으로 셉니다.
- 멈추는 비율은 `KAKAOMAP_QUOTA_RATIO`로 **낮추기만** 됩니다(0.95보다 높이는 설정은 없습니다).
- 센 수는 상태 파일(`KAKAOMAP_QUOTA_STATE_FILE`, 기본 `~/.local/state/kakaomap-mcp/quota.json`)에 날짜·API·수만 적습니다. 카카오 응답은 저장하지 않습니다.
- 같은 키를 다른 프로그램에서도 쓰면 그 몫은 이 서버가 세지 못합니다.
- 요금표는 바뀔 수 있습니다. [카카오 디벨로퍼스 쿼터](https://developers.kakao.com/docs/latest/ko/getting-started/quota)와 [카카오모빌리티 가격](https://developers.kakaomobility.com/price/)을 보세요.

상세 데이터(비공식)는 따로 **하루 500번·동시 2개·호출 사이 0.5초**로 묶여 있습니다(`KAKAOMAP_DETAIL_DAILY_LIMIT` 최대 1000, `KAKAOMAP_DETAIL_CONCURRENCY` 최대 3, `KAKAOMAP_DETAIL_INTERVAL` 최소 0.3초). 별점으로 거르는 검색은 결과 장소마다 한 번씩 부르므로(한 쪽 15곳이면 15번), 근처 맛집은 `area_ranking`(2~3번)이 가장 적게 듭니다. 403이 오면 그날은 상세 데이터를 끕니다.

## 설치

파이썬 3.10 이상.

```sh
# uv (권함): 설치 없이 바로 실행
uvx --from git+https://github.com/whaleblue248/kakaomap-mcp kakaomap-mcp
```

```sh
# pip
pip install git+https://github.com/whaleblue248/kakaomap-mcp
kakaomap-mcp            # stdio
kakaomap-mcp --http     # http://127.0.0.1:7985/mcp
```

```sh
# Docker (HTTP + Bearer). secrets/kakao_rest_api_key, secrets/http_bearer 두 파일을 먼저 만든다
docker compose -f deploy/docker-compose.example.yml up -d
```

설정은 환경 변수로 합니다. 전체는 [.env.example](.env.example).

| 변수 | 기본 | 뜻 |
|---|---|---|
| `KAKAO_REST_API_KEY` / `_FILE` | 없음 | 카카오 REST API 키(또는 키가 든 파일) |
| `KAKAOMAP_HTTP_BEARER` / `_FILE` | 없음 | HTTP 모드에서 요구할 `Authorization: Bearer` 값. 루프백 밖에서 들으면 꼭 있어야 뜸 |
| `KAKAOMAP_ENABLE_PLACE_DETAIL` | `1` | `0`이면 상세·후기·사진·순위를 끔 |
| `KAKAOMAP_DETAIL_DAILY_LIMIT` | `500` | 상세 데이터 하루 호출 상한(최대 1000) |
| `KAKAOMAP_DETAIL_CONCURRENCY` | `2` | 상세 데이터 동시 호출(최대 3) |
| `KAKAOMAP_DETAIL_INTERVAL` | `0.5` | 상세 데이터 호출 사이 초(최소 0.3) |
| `KAKAOMAP_QUOTA_STATE_FILE` | `~/.local/state/kakaomap-mcp/quota.json` | 사용량 상태 파일 |
| `KAKAOMAP_QUOTA_RATIO` | `0.95` | 무료량의 몇 %에서 멈출지(낮추기만 됨) |

## Claude에 연결하기

**Claude Desktop**: 설정 → 개발자 → 설정 편집(`claude_desktop_config.json`)에 넣고 다시 켭니다.

```json
{
  "mcpServers": {
    "kakaomap": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/whaleblue248/kakaomap-mcp", "kakaomap-mcp"],
      "env": { "KAKAO_REST_API_KEY": "여기에 키" }
    }
  }
}
```

**Claude Code**:

```sh
claude mcp add kakaomap -e KAKAO_REST_API_KEY=여기에키 -- uvx --from git+https://github.com/whaleblue248/kakaomap-mcp kakaomap-mcp
```

**claude.ai**(웹·앱): claude.ai는 내 컴퓨터의 stdio 서버를 못 부르므로, 서버를 HTTP 모드로 띄우고 **HTTPS 공개 주소** 뒤에 둬야 합니다(리버스 프록시·터널 등).

1. 서버에서 `KAKAOMAP_HTTP_BEARER`(긴 무작위 값)를 정하고 `kakaomap-mcp --http`로 띄웁니다(Docker 예를 쓰면 됨).
2. HTTPS 리버스 프록시가 `https://<내 도메인>/mcp`를 `127.0.0.1:7985/mcp`로 넘기게 합니다.
3. claude.ai **설정 → 커넥터 → 사용자 지정 커넥터 추가**에 그 주소를 넣고, 인증 헤더 `Authorization: Bearer <값>`을 넣을 수 있으면 넣습니다. 헤더를 넣을 수 없으면 OAuth를 주는 프록시 뒤에 두세요(이 저장소에는 OAuth 서버가 없습니다).

연결한 뒤 Claude에게 "kakaomap status 보여 줘"라고 하면 키·한도·상세 켜짐 여부가 보입니다.

## 개인정보와 저장

- **저장 없음**: 카카오 응답은 그 호출 안에서만 쓰고 버립니다(캐시·DB 없음). 디스크에 쓰는 것은 사용량 상태 파일 하나뿐이며 시험으로 확인합니다.
- **작성자 정보 없음**: 후기·사진에는 닉네임·프로필 사진·작성자 ID·레벨·팔로워·작성자 별점 평균이 붙어 오지만, 코드가 허용한 필드(글·별점·날짜·좋아요 수·사진 주소·강점)만 꺼내고 나머지는 버립니다. 이 동작은 끄는 설정이 없습니다. 블로그 이름·동영상 업로더 이름도 주지 않습니다.
- 후기 글의 저작권은 작성자에게 있습니다. 받은 글을 저장하거나 다시 배포하지 마세요.

## 개발

```sh
uv venv && uv pip install -e ".[dev]"
make check      # pytest(가짜 응답, 키 없이 돎) + 비밀값 검사(gitleaks, 없으면 간단 검사)
```

시험은 `tests/fixtures/`의 녹화한 가짜 응답으로 돌고 카카오를 부르지 않습니다. 녹화한 응답의 작성자 정보와 후기 글은 가짜 값으로 바꿔 두었고, 시험은 그 가짜 닉네임이 출력에 나오지 않는지 봅니다.

## 라이선스

MIT. [LICENSE](LICENSE)
