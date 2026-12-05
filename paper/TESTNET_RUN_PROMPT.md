# TESTNET_RUN_PROMPT.md — Base Sepolia 실행 프롬프트

집 PC(`C:\work\open_x402_insurance_guard`)에서 **OpenCode에 그대로 붙여넣어** Base Sepolia 공개 테스트넷 배포·정산 5건을 실측하고, 그 결과를 원고와 계획서에 반영하는 안내서다.
절차의 정본은 `PLAN.md` §10.1이며, 이 문서는 (1) 사람이 먼저 확인할 사전 조건, (2) OpenCode에 넣을 프롬프트, (3) 실행 뒤 사람이 확인할 것, (4) 막혔을 때 대응을 담는다.

## 0. 한눈에

| 항목 | 내용 |
| --- | --- |
| 네트워크 | Base Sepolia 공개 테스트넷, `chainId` `84532`, RPC `https://sepolia.base.org` |
| 하는 일 | `MockUSDC` + `InsuranceSettlement` 배포 2건, A2가 허용한 정산 경로(`settle`) 5건 |
| 드는 비용 | 테스트 ETH 약 `0.00003 ETH` (시뮬레이션 기준 총 `2,557,033` gas · max fee `0.01001 gwei`) |
| 남는 산출물 | `paper/artifacts/testnet_base_sepolia.json`, `paper/draft_en.md` §4.2, `paper/summary_ko.md` §5.4, `PLAN.md` §10.1 상태 줄 |
| 걸리는 시간 | 사전 조건이 갖춰져 있으면 5~10분 (faucet 대기 제외) |

이 스크립트는 Python 게이트를 거치지 않고 **허용된 정산 경로만** 재현한다(로컬 `paper/artifacts/onchain_gas.json`을 만든 것과 같은 방식). 즉 "A2에서 차단된 요청"은 테스트넷에서도 트랜잭션을 만들지 않으므로, 이 실측의 주장 범위는 **"로컬 anvil에서 측정한 배포·허용 정산 경로가 공개 L2에서도 동일하게 동작한다"**까지다.

---

## 1. 사전 조건 — 사람이 실행 전에 한 번 (5분)

프롬프트를 붙여넣기 전에 아래 5개를 확인한다. **하나라도 실패하면 OpenCode를 돌리지 말고 그 항목부터 해결한다.** (실패한 채로 돌리면 에이전트가 몇 분을 헛쓰고 "키가 없다"만 보고한다.)

### 1-1. 저장소 최신화

```bash
cd /c/work/open_x402_insurance_guard      # PowerShell: cd C:\work\open_x402_insurance_guard
git pull --rebase
git status                                 # 기대: nothing to commit, working tree clean
```

`.env.example`, `PLAN.md` §10.1, 이 문서(`paper/TESTNET_RUN_PROMPT.md`)가 로컬에 있어야 한다.

### 1-2. `.env` 준비

```bash
cp .env.example .env        # 이미 있으면 생략
```

`.env`에 두 줄을 채운다. **테스트 전용 지갑**의 키만 넣는다. 실제 자산이 있는 지갑 키는 절대 쓰지 않는다.

```dotenv
BASE_SEPOLIA_RPC_URL=https://sepolia.base.org
TESTNET_PRIVATE_KEY=<0x + 64자리 16진수>
```

빈 값·오타·줄 끝 공백이 없으면 된다. 형식 검사(키 자체는 출력하지 않는다):

```bash
grep -Eq '^BASE_SEPOLIA_RPC_URL=https://' .env && echo "rpc ok"
grep -Eq '^TESTNET_PRIVATE_KEY=(0x)?[0-9a-fA-F]{64}$' .env && echo "key format ok"
```

> Windows 메모장으로 저장하면 줄 끝에 `\r`이 붙어 키 파싱이 깨진다. VS Code에서 LF로 저장하거나, 명령에서 `tr -d '\r'`로 제거한다(§2 프롬프트에 반영돼 있다).

### 1-3. 테스트 ETH 잔액 ≥ 0.001 ETH

```bash
KEY=$(grep '^TESTNET_PRIVATE_KEY=' .env | cut -d= -f2 | tr -d '\r\n')
RPC=$(grep '^BASE_SEPOLIA_RPC_URL=' .env | cut -d= -f2 | tr -d '\r\n')
ADDR=$(cast wallet address --private-key "$KEY")     # 주소만 출력된다
echo "wallet: $ADDR"
cast chain-id --rpc-url "$RPC"                        # 기대: 84532
cast balance "$ADDR" --ether --rpc-url "$RPC"         # 기대: 0.001 이상
```

필요량은 `0.00003 ETH` 수준이라 0.001 ETH면 30배 이상 여유가 있다. 잔액이 0.001 ETH 미만이면 faucet에서 받는다. 2026-12-06 기준으로 확인된 곳:

| Faucet | 받는 양 | 조건 |
| --- | --- | --- |
| Alchemy `https://www.alchemy.com/faucets/base-sepolia` | 0.1 ETH / 24시간 | 계정 불필요, 단 지갑에 메인넷 ETH 실적이 있어야 함 |
| QuickNode `https://faucet.quicknode.com/base/sepolia` | 기본 drip / 12시간 | 지갑 연결, 소액 메인넷 잔액 필요 |
| Coinbase CDP `https://portal.cdp.coinbase.com/products/faucet` | 0.0001 ETH / claim (24시간 1,000회) | CDP 계정 필요 |

faucet이 막히면 그것 자체가 이번 실행의 유일한 외부 의존이다. 억지로 우회하지 말고 "테스트 ETH 없음"으로 멈추고 보고한다.

### 1-4. Foundry

```bash
forge --version      # 기대: 1.10.1 이상 (논문에 적은 측정 버전과 동일)
cd contracts && forge build && cd ..
```

`forge: command not found`면 Git Bash에서 `/c/Users/<사용자>/.foundry/bin/foundryup`을 직접 실행한다(2026-12-05에 PATH 문제를 이렇게 넘겼다).

### 1-5. `.env`가 커밋되지 않는지

```bash
git check-ignore -v .env              # 기대: .gitignore:25:.env
git ls-files --error-unmatch .env     # 기대: error: did not match (추적 안 됨)
```

`.env.example`만 추적된다(`!.env.example`). 이 확인은 OpenCode도 [1]단계에서 다시 한다.

---

## 2. OpenCode에 붙여넣을 프롬프트

아래 블록 전체를 복사해 집 PC의 OpenCode 세션(저장소 루트)에 붙여넣는다. 블록 안의 경로·명령·JSON 스키마는 이 저장소 기준으로 실제 확인한 값이다.

```text
너는 이 저장소(open_x402_insurance_guard)에서 Base Sepolia 공개 테스트넷 실측을 수행하는 코딩 에이전트다. PLAN.md §10.1과 paper/TESTNET_RUN_PROMPT.md를 먼저 읽고, 아래 [0]~[7]을 순서대로 수행하라. 값을 추정해서 채우지 말고, 확인하지 못한 항목은 "미확인"으로 적어라.

[0] 최신화
- `git pull`(실패하면 `git pull --rebase`)로 원격 변경을 받아라. 반영돼야 하는 파일: `.env.example`, `PLAN.md`(§10.1), `paper/TESTNET_RUN_PROMPT.md`.
- `git status`가 깨끗하지 않으면 커밋하지 말고, 남아 있는 변경 파일 목록만 보고하고 멈춰라.

[1] 비밀 취급 — 위반하면 작업 실패로 간주한다
- `.env`는 절대 커밋하지 마라. `git check-ignore -v .env`가 `.gitignore:...:.env`를 출력하면 정상이다.
- 개인키·니모닉·RPC 키를 코드, 로그, 커밋 메시지, JSON, 최종 보고에 남기지 마라. 키는 `.env`에서 읽어 환경변수로만 전달하고 `echo`·`cat .env`·`print`로 출력하지 마라(키를 다뤄야 하면 `cast wallet address`처럼 주소만 나오는 명령만 쓴다). 지갑 주소 자체는 온체인에 공개되는 값이라 실행 로그·보고에 적어도 되지만, 커밋되는 파일(JSON·원고·PLAN)에는 넣지 마라.
- `contracts/broadcast/`와 `contracts/cache/`는 git 제외 대상이다. 브로드캐스트 산출물 파일 자체를 커밋하지 말고, 커밋할 값은 [4]의 JSON에만 옮겨 적어라.
- 테스트 전용 지갑과 테스트 ETH만 쓴다. 실제 자산이 있는 지갑·메인넷 키는 쓰지 않는다.

[2] 사전 점검 — 하나라도 실패하면 배포하지 말고 멈추고 보고
- `cd contracts && forge build`가 오류 없이 끝나는지 확인(경고는 무시 가능).
- `.env`에서 값을 읽어 체인 ID가 84532인지 확인: `cast chain-id --rpc-url "$RPC"`.
- 지갑 주소와 잔액만 확인: `cast wallet address --private-key "$KEY"`, `cast balance "$ADDR" --ether --rpc-url "$RPC"`. 잔액이 0.001 ETH보다 적으면 배포하지 말고 "faucet으로 테스트 ETH 필요, 현재 잔액 X"만 보고하고 멈춰라.

[3] 배포 + 정산 5건 (PLAN.md §10.1 절차)
Git Bash 기준:
  cd contracts
  export ANVIL_PRIVATE_KEY=$(grep '^TESTNET_PRIVATE_KEY=' ../.env | cut -d= -f2 | tr -d '\r\n')
  export ETH_RPC_URL=$(grep '^BASE_SEPOLIA_RPC_URL=' ../.env | cut -d= -f2 | tr -d '\r\n')
  forge script script/AnvilSettlement.s.sol:AnvilSettlementScript --rpc-url "$ETH_RPC_URL" --broadcast --slow -vv
PowerShell이면 PLAN.md §10.1의 PowerShell 블록에 `.Trim()`만 덧붙여 쓴다(CRLF 제거):
  $env:ANVIL_PRIVATE_KEY = ((((Get-Content ../.env | Select-String '^TESTNET_PRIVATE_KEY=') -split '=',2)[1])).Trim()
  $env:ETH_RPC_URL = ((((Get-Content ../.env | Select-String '^BASE_SEPOLIA_RPC_URL=') -split '=',2)[1])).Trim()
  forge script script/AnvilSettlement.s.sol:AnvilSettlementScript --rpc-url $env:ETH_RPC_URL --broadcast --slow -vv
이 스크립트가 하는 일: MockUSDC 배포 → InsuranceSettlement 배포(facilitator=실행 지갑, 건당 한도 5 mUSDC) → 정책 keccak256("anvil-policy") 한도 20 mUSDC 설정 → EIP-3009 서명으로 settle 5건(각 1 mUSDC). 서명자는 스크립트 내부 공개 테스트 키이고 토큰은 테스트용 MockUSDC라 실제 자산 이동은 없다.
- 성공 판정: settle 5건의 receipt status가 모두 1. 브로드캐스트 기록은 `contracts/broadcast/AnvilSettlement.s.sol/84532/run-latest.json`에 남는다. forge가 출력하는 완료 문구는 버전에 따라 다르므로, 성공 여부는 화면 문구가 아니라 receipt `status`로만 판정하라.
- 이전 실행의 컨트랙트 주소나 TX 해시를 재사용하지 마라. 매 실행은 새 배포 2건 + settle 5건이다.
- 일부만 성공했으면(예: 배포는 됐고 settle 3건 실패) 성공분만 기록하고, 실패 건수와 에러 원문을 보고하라. 재시도는 에러 원인을 고친 뒤에만 한다.

[4] 산출물 JSON — `paper/artifacts/testnet_base_sepolia.json`
PLAN.md §10.1의 스키마를 그대로 따르고, 다음 필드만 실제 값으로 채운다: network, chain_id(84532), rpc_url, explorer, measured_at_utc(UTC ISO-8601), git_commit(짧은 해시), contracts.mock_usdc, contracts.insurance_settlement, policy_id, per_transaction_limit("5000000"), coverage_limit("20000000"), n, transactions[](claim_index, claim_id, tx_hash, block_number, gas_used, status, basescan_url), gas_summary(min/p50/mean/max), status, note.
값 출처(모두 `contracts/broadcast/AnvilSettlement.s.sol/84532/run-latest.json` 안에 있다):
- contracts 주소 2건: `transactions` 중 `transactionType`이 `CREATE`인 항목의 `contractName`(MockUSDC, InsuranceSettlement)과 `contractAddress`
- settle 5건: `function`이 `settle(`로 시작하는 항목. `claim_id`는 그 항목의 `arguments[0]`, `tx_hash`는 `hash`, `block_number`·`gas_used`·`status`는 `hash`로 매칭한 `receipts[]` 항목의 `blockNumber`·`gasUsed`(16진 문자열)와 `status`
- `policy_id`는 `0x8109be0c12743985413e69edec1acfbaf6437a2cb6db0ed59e7ef014246886f8`(keccak256("anvil-policy"))
- `basescan_url`은 `https://sepolia.basescan.org/tx/<tx_hash>`
- `gas_summary`의 p50은 로컬 `onchain_gas.json`과 같은 정의(정렬 후 `int(n*0.5)-1` 인덱스)로 계산해 두 산출물의 정의를 맞춘다.
- `paper/scripts/extract_anvil_gas.py`를 그대로 돌리지 마라. 그 스크립트는 `chain_id`를 31337로 박고 `table4_gas.csv`를 덮어써서 로컬 산출물을 깨뜨린다. 위 브로드캐스트 JSON에서 직접 읽어라.
- 개인키·니모닉·지갑 주소·RPC 키 필드는 어떤 이름으로도 넣지 마라. TX 해시와 claim_id는 공개 정보다.
- 부분 성공이면 `n`을 실제 성공 건수로, 최상위 `status`를 "partial: N of 5 settlements"처럼 사실대로 적는다.

[5] 원고·계획서 갱신
- `paper/draft_en.md` §4.2 On-chain settlement: 로컬 anvil(31337) 문단 다음에 Base Sepolia 실측 문단을 추가한다. chainId, 컨트랙트 주소 2건, settle 5건의 TX 해시(표: claim_index, tx_hash, block, gas_used)와 BaseScan 링크, 그리고 "receipt gasUsed는 실행 가스이며 L1 데이터 수수료는 별도로 청구되어 여기에 포함되지 않는다"는 문장을 넣는다. §7 한계의 "the chain is local Anvil" 문장은 그대로 두되, 이 테스트넷 5건이 "로컬 전용"이라는 한계를 부분적으로 좁힌다는 한 문장을 해당 문단에 덧붙인다. 로컬 anvil 수치(§5.4의 107,170 등)는 절대 덮어쓰지 말고 테스트넷 값은 별도로 적는다.
- `paper/summary_ko.md` §5.4: 같은 사실을 한 단락으로 추가한다(네트워크, 컨트랙트 주소, 5건 TX 링크, gas 요약, 로컬 측정과의 차이).
- `PLAN.md` §10.1: 마지막 "현재 상태 (2026-12-06)" 줄을 실측 완료 내용(실행일, 커밋 해시, 컨트랙트 주소, 5건 TX, gas 요약)으로 교체하고, §10 체크리스트의 "Base Sepolia 공개 테스트넷 배포 + A2 통과 정산 5건" 항목을 `[x]`로 바꾼다.
- 수치·링크는 [4]의 JSON과 100% 일치해야 한다. 원고에 다른 숫자를 손으로 적지 마라.

[6] 커밋·푸시·보고
- `git add paper/artifacts/testnet_base_sepolia.json paper/draft_en.md paper/summary_ko.md PLAN.md`
- `git status`로 `.env`, `contracts/broadcast/`, `contracts/cache/`가 스테이징에 없는지 확인한다.
- 커밋 메시지: `docs(testnet): record Base Sepolia deployment and 5 settlements`
- `git push origin main` 후 보고: 커밋 해시, 변경 파일 목록, 컨트랙트 주소 2건, settle 5건의 BaseScan 링크, gas 요약(min/p50/mean/max), 소모한 테스트 ETH 추정치, 그리고 남은 것(예: Basescan 소스 검증 미실시).

[7] 실패 시 보고 형식
- 어디까지 진행됐는지(사전 점검만/배포만/정산 n건), 에러 원문(키는 가리고, 지갑 주소·TX 해시는 그대로), 소모한 테스트 ETH, 다음에 필요한 것(자금, RPC 변경, 버전 업 등)을 적는다.
- 실패를 성공처럼 적거나 빈 필드를 그럴듯한 값으로 채우지 마라.
```

---

## 3. 실행 뒤 사람이 확인할 것

OpenCode가 "완료"라고 했을 때, 아래 4개만 보면 된다.

1. **Basescan에서 5건이 실제로 성공했는지** — `paper/artifacts/testnet_base_sepolia.json`의 `transactions[].basescan_url`을 열어 `Status: Success`, `To: InsuranceSettlement 주소`, `Value: 0`(금액은 토큰 전송)인지 확인.
2. **커밋에 비밀이 없는지**

   ```bash
   git log -1 --stat                        # 기대: 4개 파일만
   git grep -n "TESTNET_PRIVATE_KEY"        # 기대: .env.example 한 줄만
   git ls-files --error-unmatch .env        # 기대: did not match
   ```

3. **원고·계획서 숫자가 JSON과 같은지** — `PLAN.md` §10.1 상태 줄, `paper/draft_en.md` §4.2, `paper/summary_ko.md` §5.4의 컨트랙트 주소·TX 해시가 JSON과 같은지 눈으로 대조.
4. **커밋 해시**를 받아 두면 이후 논문 수정·재현 기록에 쓸 수 있다.

---

## 4. 막혔을 때 (증상 → 원인 → 조치)

| 증상 | 원인 | 조치 |
| --- | --- | --- |
| `environment variable not found: ANVIL_PRIVATE_KEY` | `.env` 경로 오류, 빈 값, `\r`, 값의 따옴표 | 저장소 루트에서 `../.env` 경로 확인, `tr -d '\r\n'` 적용, 키 값의 따옴표 제거 |
| `insufficient funds for gas * price + value` | 테스트 ETH 부족 | faucet에서 0.001 ETH 이상 받기 |
| `AuthorizationNotYetValid` / `AuthorizationExpired` | 서명 유효구간(±1시간)을 벗어난 채 브로드캐스트 | 원인(대기·재시도) 해소 후 새로 실행. 이전 TX 재사용 금지 |
| `nonce too low` / `replacement transaction underpriced` | 같은 지갑으로 다른 실행이 동시에 돌고 있음 | 한 실행만 남기고 재실행 |
| `HTTP 413`, `rate limit`, `429` | `sepolia.base.org` 공용 RPC 제한 | `BASE_SEPOLIA_RPC_URL`을 `https://base-sepolia-rpc.publicnode.com` 또는 `https://base-sepolia.drpc.org`로 잠시 바꾼다(2026-12-01 점검에서 둘 다 `eth_chainId` 정상) |
| `forge: command not found` | PATH 미설정(Git Bash) | `/c/Users/<사용자>/.foundry/bin/foundryup` 직접 실행 |
| Basescan에서 `Pending` | Base는 블록이 약 200ms라 전파에 몇 초 걸림 | 10초 뒤 새로고침 |
| 정산 5건 중 일부 revert | 누적한도·중복 등 정책 조건 위반 | receipt와 revert 이유를 보고. 스크립트 조건(건당 1 mUSDC, 한도 20 mUSDC)을 임의로 바꾸지 말 것 |

---

## 5. 나중에 할 일 (이번 범위 아님)

- **Basescan 소스 검증**: 리뷰어가 컨트랙트를 직접 보려면 소스가 등록돼 있는 편이 좋다. Etherscan/Basescan API 키가 있으면 `forge verify-contract <주소> src/MockUSDC.sol:MockUSDC --chain base-sepolia --etherscan-api-key <키>`, 없으면 Basescan 화면에서 수동 등록. 이번 실측 JSON 스키마에는 검증 여부 필드를 넣지 않았다.
- `README.md`에 테스트넷 배포·TX 링크 한 줄 추가(현재 README에는 테스트넷 언급 없음).
- `AGENTS.md` §3의 "테스트넷 RPC 호출 금지" 규칙에 §10.1 예외를 명시하는 문장 추가(지금은 PLAN.md §10.1이 예외 근거이며, §2 프롬프트가 이를 전제로 한다).

---

## 부록 A. 브로드캐스트 JSON → 산출물 JSON 변환 스니펫 (선택)

[4]를 손으로 옮겨 적기 번거로우면 저장소 루트에서 아래를 실행한다. 필드 매핑과 p50 정의는 로컬 `onchain_gas.json`과 같다. **로컬 산출물(`onchain_gas.json`, `table4_gas.csv`)은 건드리지 않는다.** 개인키는 읽지도 쓰지도 않는다.

```bash
python - <<'PY'
import json, statistics, subprocess
from datetime import datetime, timezone
from pathlib import Path

RUN = Path("contracts/broadcast/AnvilSettlement.s.sol/84532/run-latest.json")
OUT = Path("paper/artifacts/testnet_base_sepolia.json")

run = json.loads(RUN.read_text(encoding="utf-8"))
receipts = {r["transactionHash"].lower(): r for r in run["receipts"]}
deployed = {t["contractName"]: t["contractAddress"]
            for t in run["transactions"] if t.get("transactionType") == "CREATE"}

rows = []
for t in (x for x in run["transactions"] if str(x.get("function", "")).startswith("settle(")):
    r = receipts[t["hash"].lower()]
    rows.append({
        "claim_index": len(rows),
        "claim_id": t["arguments"][0],
        "tx_hash": t["hash"],
        "block_number": int(r["blockNumber"], 16),
        "gas_used": int(r["gasUsed"], 16),
        "status": "success" if int(r["status"], 16) == 1 else "reverted",
        "basescan_url": f"https://sepolia.basescan.org/tx/{t['hash']}",
    })

commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                        capture_output=True, text=True).stdout.strip()
if not commit:
    raise SystemExit("저장소 루트에서 실행해야 합니다 (git rev-parse 실패)")

gas = [row["gas_used"] for row in rows]
ordered = sorted(gas)
p50 = float(ordered[max(0, min(len(ordered) - 1, int(len(ordered) * 0.5) - 1))])
artifact = {
    "network": "base-sepolia",
    "chain_id": int(run["chain"]),
    "rpc_url": "https://sepolia.base.org",
    "explorer": "https://sepolia.basescan.org",
    "measured_at_utc": datetime.now(timezone.utc).isoformat(),
    "git_commit": commit,
    "contracts": {"mock_usdc": deployed["MockUSDC"],
                  "insurance_settlement": deployed["InsuranceSettlement"]},
    "policy_id": "0x8109be0c12743985413e69edec1acfbaf6437a2cb6db0ed59e7ef014246886f8",
    "per_transaction_limit": "5000000",
    "coverage_limit": "20000000",
    "n": len(rows),
    "transactions": rows,
    "gas_summary": {"min": min(gas), "p50": p50,
                    "mean": statistics.fmean(gas), "max": max(gas)},
    "status": "measured on Base Sepolia testnet",
    "note": "테스트 전용 MockUSDC·합성 청구. 실제 자산 이동 없음. 개인키 미기록.",
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(artifact, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(artifact["gas_summary"], indent=2), "n =", artifact["n"])
PY
```

거래가 5건이 아니면 스니펫을 그대로 쓰지 말고 `n`·`status`를 손보고, 원인을 보고한다.

---

## 부록 B. 이 문서를 만들며 실제로 확인한 것 (2026-12-06)

- **Foundry 1.10.1로 `contracts` 빌드 통과** (`forge build`, 경고만 있음). `solc 0.8.24` 고정.
- **Base Sepolia에서 브로드캐스트 없이 시뮬레이션 완주**: `forge script ...AnvilSettlementScript --rpc-url https://sepolia.base.org` → `Chain 84532`, `Estimated total gas used for script: 2557033`, `Estimated amount required: 0.00002559590033 ETH`(max fee `0.01001 gwei`). 시뮬레이션의 broadcaster는 스크립트 내부 공개 테스트 키를 임시로 썼고, **실제 전송은 하지 않았다**(워크스페이스에 자금 있는 테스트 키가 없다). 즉 체인 호환성(chainId 84532, EIP-712 도메인, `eth_estimateGas`)은 확인됐고, 실제 브로드캐스트 성공은 아직 미확인이다.
- **`policy_id` 실값**: `keccak256("anvil-policy")` = `0x8109be0c12743985413e69edec1acfbaf6437a2cb6db0ed59e7ef014246886f8` (`cast keccak`로 확인). PLAN.md 스키마는 이 값을 요구한다.
- **브로드캐스트 JSON 구조 확인**: `transactions[]`에 `transactionType`(CREATE/CALL), `contractName`, `contractAddress`, `function`, `arguments`, `hash`, 그리고 `receipts[]`(16진 `blockNumber`·`gasUsed`·`status`)가 들어 있다. dry-run은 `.../84532/dry-run/run-latest.json`, 실제 브로드캐스트는 `.../84532/run-latest.json`에 남는다.
- **git 제외 확인**: `.gitignore` 25행 `.env`, 34~36행 `out/`·`cache/`·`broadcast/` (`git check-ignore -v`로 확인). 즉 브로드캐스트·캐시·`.env`는 커밋되지 않는다.
- **`paper/scripts/extract_anvil_gas.py`의 함정**: `chain_id`를 `31337`로 하드코딩하고 `table4_gas.csv`를 덮어쓴다 → 테스트넷에는 그대로 쓰면 안 된다(§2 [4]에 금지로 적음).
- **faucet 현황**: 위 §1-3 표. Alchemy가 0.1 ETH로 가장 넉넉하지만 메인넷 실적 조건이 있고, CDP는 계정이 필요하며 claim당 0.0001 ETH다.
