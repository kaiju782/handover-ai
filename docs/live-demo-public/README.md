# Quick 앱 Public(무로그인) 공개 링크 · 사내 업무 시스템 채팅 미니앱 생성 시연 캡처 (2026-12-22)

AWS Quick Free 체험 계정(`074416823212`)의 미니앱 4종을 **게시(Publish) + Public 공개**로 전환한 뒤, 로그아웃 상태의 새 브라우저(쿠키 없음)에서 실제로 열리는지 확인한 화면과, 사내 업무 시스템 시연 화면에 그 공개 링크와 "채팅으로 미니앱 만들기" 시연 흐름을 반영한 캡처입니다.

## 공개 링크 4종 (무로그인)

- 공유 스페이스 — **경영지원본부 업무 인수인계 스페이스**: <https://quick.aws.com/sn/account/074416823212/start/spaces/6338cd70adb941559fd9504b6d16e41e> (스페이스는 **AWS Quick 로그인 필요** — 무로그인 Public 공개는 미니앱 4종만 지원)

| 앱 | appId | 공개 URL |
| --- | --- | --- |
| 업무 인수인계 체크리스트 | `40f5196d-28ed-4afb-9aa1-5106cb600887` | https://quick.aws.com/sn/accounts/074416823212/apps/40f5196d-28ed-4afb-9aa1-5106cb600887/public/app |
| 케이워터기술 계약 현황 대시보드 | `cc67019f-4864-4cb6-85a9-86a4684fd84e` | https://quick.aws.com/sn/accounts/074416823212/apps/cc67019f-4864-4cb6-85a9-86a4684fd84e/public/app |
| 케이워터기술 업무인계인수서 | `49f44f4a-ec59-4cec-a871-350c767ed3e3` | https://quick.aws.com/sn/accounts/074416823212/apps/49f44f4a-ec59-4cec-a871-350c767ed3e3/public/app |
| 문서 검색·일괄 수정 도구 | `a2197e6b-145d-4506-9c10-56d85cb05b68` | https://quick.aws.com/sn/accounts/074416823212/apps/a2197e6b-145d-4506-9c10-56d85cb05b68/public/app |

- Quick 공유창 UI가 보여 주는 `spaceneedle.amazon.com` 주소는 공개 DNS가 없어 열리지 않습니다. 같은 경로의 `quick.aws.com` 주소를 써야 로그인 없이 열립니다.
- Quick Apps는 외부 `iframe` 임베드가 차단(`X-Frame-Options: DENY`, `Content-Security-Policy: frame-ancestors 'none'`)되어 새 창으로 엽니다.
- 실도입 시에는 **사내 SSO(IAM Identity Center) 로그인 후 새 창 실행(Enterprise 권장)**, 시연용으로는 **Public 공개 링크(무로그인, Free·Plus)** 를 씁니다. Public은 인터넷에서 누구나 열 수 있으므로 대외비·민감 자료는 올리지 않습니다.
- Quick Sight 대시보드·시각화·Q 검색바 임베드와 도메인 허용 목록은 Enterprise 전용이며, 현재 Free 체험 계정에는 대시보드·분석·데이터 메뉴가 없습니다.

## 캡처 목록

| 파일 | 내용 |
| --- | --- |
| `01_checklist_public_loggedout.png` | 업무 인수인계 체크리스트 — 로그아웃 상태 공개 링크 실행(인계자 선택 후 5건·진행률 20%) |
| `02_contract_dashboard_public_loggedout.png` | 계약 현황 대시보드 — 로그아웃 상태 공개 링크 실행(KPI 4개·막대·도넛·주의 계약 2건) |
| `03_handover_form_public_loggedout.png` | 업무인계인수서 — 로그아웃 상태 공개 링크 실행(별지 제12호서식 입력폼·미리보기) |
| `04_doc_search_edit_public_loggedout.png` | 문서 검색·일괄 수정 도구 — 로그아웃 상태 공개 링크 실행 |
| `05_krm_quick_space_public_links.png` | 사내 업무 시스템 `Quick 스페이스 · 미니앱` 탭 — `스페이스 열기` 링크(로그인 필요)·Public 공개 링크 4종 반영 (배포 URL `/krm_demo` 실제 화면) |
| `06_krm_chat_miniapp_progress.png` | 업무 AI 도우미 채팅 — `비품 신청 현황 관리 미니앱 만들어줘` 요청 후 단계별 진행 중 (배포 URL) |
| `07_krm_chat_miniapp_done.png` | 같은 요청의 완료 상태 — 4단계 완료·`미니앱 탭에서 보기` 버튼·시연용 안내 (배포 URL) |
| `08_krm_quick_space_chat_added.png` | `Quick 스페이스 · 미니앱` 탭에 추가·강조된 `비품 신청 현황 관리`(시연용) 카드 (배포 URL) |

## 채팅 미니앱 생성 시연에 대한 안내

`비품 신청 현황 관리` 카드는 사내 업무 시스템 데모 화면 안의 **시연용 시뮬레이션**입니다. 실제 신규 앱 생성은 AWS Quick의 `앱 → 생성`에서 이뤄지며, 사내 업무 시스템 화면은 도입 후 업무 흐름을 보여 주기 위한 것입니다. 카드와 채팅에는 `시연용` 배지와 같은 안내가 표시됩니다. 새로고침까지 localStorage에 유지되고, 중복 요청은 안내만 하며, `채팅 생성 앱 초기화` 버튼으로 원래 4종 상태로 되돌릴 수 있습니다.

Raw URL 예: `https://raw.githubusercontent.com/kaiju782/handover-ai/main/docs/live-demo-public/05_krm_quick_space_public_links.png`
