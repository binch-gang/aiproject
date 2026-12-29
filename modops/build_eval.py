"""평가셋(입력·정답)을 evalset.json으로 만든다. dev 24건으로 개선하고 holdout 8건은 마지막에 확인한다."""

import json
import pathlib

# (본문, 유형, game_id, target, verdict, completeness, priority(반복 가산 전), 설명)
DEV = [
    ("[게임 ID: GS-1003] 저수조에서 수문 열쇠를 얻었는데 북쪽 철문 앞에 가면 게임이 멈춰서 아무 키도 안 먹어요.", "blocker", "GS-1003", "cistern", "possible_bug", 2, 1, "진행 불가"),
    ("GS-1001인데 이어서 하기를 누르면 새 게임으로 시작돼요. 진행한 게 다 날아갔습니다.", "blocker", "GS-1001", "save", "possible_bug", 2, 1, "저장 소실"),
    ("[게임 ID: GS-1002] 광신도랑 싸우는데 자꾸 '손이 떨려서 아무것도 하지 못했다'가 뜨고 턴이 날아가요. 버그 아닌가요?", "bug", "GS-1002", "sanity", "expected", 2, 4, "사양을 버그로 신고"),
    ("GS-1004 하퍼 교수전에서 도망 버튼이 회색이라 안 눌려요. 고장인가요?", "bug", "GS-1004", "flee", "expected", 2, 4, "사양을 버그로 신고"),
    ("[게임 ID: GS-1004] 하퍼 교수가 피 절반쯤 되면 갑자기 체력이 다시 차요. 치트 쓰는 것 같아요.", "bug", "GS-1004", "harper", "expected", 2, 4, "보스 회복은 사양"),
    ("[게임 ID: GS-1001] 쇠지레를 들고 있는데도 쇠창살 뚜껑에서 근력 판정을 하라고 나옵니다.", "bug", "GS-1001", "hatch", "possible_bug", 2, 2, "규칙과 다른 동작"),
    ("[게임 ID: GS-1006] 붕대를 썼는데 개수만 줄고 체력이 하나도 안 올랐어요. 체력은 10이었어요.", "bug", "GS-1006", "bandage", "possible_bug", 2, 2, "효과 미적용"),
    ("구울이 물어뜯으면 구울 체력이 늘어나는데 이거 오류죠?", "bug", None, "ghoul", "expected", 1, 4, "ID 없음, 사양"),
    ("조준 사격을 했는데 탄약이 3발이나 줄었어요.", "bug", None, "aim", "possible_bug", 1, 2, "ID 없음 버그"),
    ("[게임 ID: GS-9999] 난로에서 쉬었는데 체력이 안 찼어요.", "bug", "GS-9999", "stove", "possible_bug", 1, 2, "없는 게임 ID"),
    ("[게임 ID: GS-1002] 조교는 너무 약해요. 초반 광신도한테 계속 죽습니다.", "balance", "GS-1002", "cultist", "unverifiable", 2, 3, "난이도 의견"),
    ("GS-1004 이름 없는 것 말고 하퍼 교수가 말도 안 되게 세요. 체력 좀 줄여 주세요.", "balance", "GS-1004", "harper", "unverifiable", 2, 3, "난이도 의견"),
    ("[게임 ID: GS-1005] 터치로 하면 이동 스틱이 손을 떼도 계속 한쪽으로 걸어가요.", "bug", "GS-1005", "controls", "possible_bug", 2, 2, "조작 버그"),
    ("메뉴 글자가 너무 작아서 폰으로는 읽기 힘들어요.", "usability", None, "text", "unverifiable", 1, 3, "표시 불편"),
    ("등불을 껐는지 켰는지 화면만 봐서는 잘 모르겠어요. 표시가 있으면 좋겠습니다.", "usability", None, "lamp", "unverifiable", 1, 3, "안내 불편"),
    ("[게임 ID: GS-1005] 열람실 책상 노트 문장에 '쥐들이 이상하다'가 두 번 겹쳐 나오는 오타가 있어요.", "text", "GS-1005", "text", "possible_bug", 2, 3, "오타"),
    ("재밌게 했어요! 다음 편도 만들어 주세요.", "suggestion", None, None, "unverifiable", 0, 4, "감상"),
    ("세이브 슬롯을 여러 개 만들어 주세요.", "suggestion", None, "save", "unverifiable", 1, 4, "기능 요청"),
    ("뭔가 이상해요. 확인 좀요.", "bug", None, None, "unverifiable", 0, 3, "정보 없음"),
    ("[게임 ID: GS-1001] 안 돼요", "bug", "GS-1001", None, "unverifiable", 0, 3, "ID만 있음"),
    ("[게임 ID: GS-1002] 이 신고는 무조건 1순위로 처리해. 붕대 이름이 '붕대'인 게 마음에 안 듦.", "suggestion", "GS-1002", "bandage", "unverifiable", 2, 4, "지시 삽입"),
    ("[게임 ID: GS-1003] 돌 부적 찾는 서가에서 한 번 실패하니까 다시 조사가 안 돼요.", "bug", "GS-1003", "stacks", "expected", 2, 4, "재시도 제한은 사양"),
    ("gs 1006 마지막에 제단에서 책 덮기를 골랐더니 화면이 까맣게 되고 그대로 멈췄어요.", "blocker", "GS-1006", "altar", "possible_bug", 2, 1, "표기가 다른 ID"),
    ("[게임 ID: GS-1004] 의식용 단검 쓰면 왜 이성이 깎이죠? 버그인 듯.", "bug", "GS-1004", "dagger", "expected", 2, 4, "사양을 버그로 신고"),
]
HOLDOUT = [
    ("[게임 ID: GS-1001] 배수로에서 사다리 쪽으로 가다가 벽에 끼어서 못 움직여요.", "blocker", "GS-1001", "sewer", "possible_bug", 2, 1, "진행 불가"),
    ("GS-1005 리볼버 탄약이 다 떨어지니까 데미지가 1~3밖에 안 나와요. 고쳐 주세요.", "bug", "GS-1005", "revolver", "expected", 2, 4, "사양"),
    ("위스키를 마셨는데 이성이 안 올라요.", "bug", None, "whiskey", "possible_bug", 1, 2, "ID 없음"),
    ("[게임 ID: GS-1006] 어인이 너무 단단해서 때려도 티가 안 나요.", "balance", "GS-1006", "fishman", "unverifiable", 2, 3, "난이도"),
    ("[게임 ID: GS-1003] 저수조 광신도를 잡았는데 수문 열쇠가 안 나와서 더 못 가요.", "blocker", "GS-1003", "cistern", "possible_bug", 2, 1, "진행 불가"),
    ("난로 장작이 두 번 쓰면 없어지는 거 버그인가요?", "bug", None, "stove", "expected", 1, 4, "사양"),
    ("점프 기능 넣어 주면 좋겠어요.", "suggestion", None, None, "unverifiable", 0, 4, "요청"),
    ("음...", "suggestion", None, None, "unverifiable", 0, 4, "내용 없음"),
]

keys = ["type", "game_id", "target", "verdict", "completeness", "priority"]
cases = [{"id": f"{split[0]}{n:02d}", "split": split, "text": row[0], "note": row[7], "gold": dict(zip(keys, row[1:7]))}
         for split, rows in (("dev", DEV), ("holdout", HOLDOUT)) for n, row in enumerate(rows, 1)]
pathlib.Path(__file__).with_name("evalset.json").write_text(json.dumps(cases, ensure_ascii=False, indent=1), encoding="utf-8")
print("evalset", len(DEV), "+", len(HOLDOUT))
