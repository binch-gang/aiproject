# 작업: 사실 조회
신고를 검토하는 데 필요한 조회 함수를 호출한다. 판단은 하지 않는다.
- game_id가 있으면 get_game_record
- target이 있으면 get_game_rules 와 get_report_history
값이 null인 항목은 조회하지 않는다.
