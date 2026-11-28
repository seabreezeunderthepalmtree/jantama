#!/usr/bin/env python3
"""四麻 AL 逆转条件练习。

运行：python3 Scripts/AL逆转条件练习.py
限制局面数：python3 Scripts/AL逆转条件练习.py -n 10
复现题目：python3 Scripts/AL逆转条件练习.py --seed 42
算点函数已内置，可独立运行，仅需 Python 标准库。
"""

import argparse
from dataclasses import dataclass
import random
import re

# ===== 庄闲练习选项：True 开启，False 关闭 =====
双方子 = True
对方亲 = True
自己亲 = True

# 默认练习必须严格反超；改为 True 可练习同点时自己顺位优先的情况。
同点算逆转 = False
符数范围 = (25, 30, 40)
和牌方式 = ("自摸", "直击", "荣和他人")
点数等级 = (
    ("满贯", 5, ("m",)),
    ("跳满", 6, ("t", "h")),
    ("倍满", 8, ("b",)),
    ("三倍满", 11, ("s",)),
)
# 0、1、2、3根场供的概率；高场供局面少出。
场供权重 = (60, 27, 10, 3)
# 0、1、2本场的概率。
本场权重 = (60, 30, 10)
# 有场供或本场时，至少90%的局面要求三种和牌方式都高于1番30符。
加点局面提高难度概率 = 0.9


def round_up_100(points):
    return (points + 99) // 100 * 100


def score(dealer, tsumo, fu, han):
    """返回支付点数元组；子家自摸按（子，亲）排列。"""
    if han >= 13:
        basic = 8000
    elif han >= 11:
        basic = 6000
    elif han >= 8:
        basic = 4000
    elif han >= 6:
        basic = 3000
    elif han >= 5:
        basic = 2000
    else:
        basic = min(fu * 2 ** (han + 2), 2000)
    if not tsumo:
        return (round_up_100(basic * (6 if dealer else 4)),)
    if dealer:
        return (round_up_100(basic * 2),)
    return (round_up_100(basic), round_up_100(basic * 2))


@dataclass(frozen=True)
class Situation:
    gap: int
    dealer: str  # 自己、上一位、其他人
    deposits: int  # 已在桌上的场供，每根1000点
    honba: int
    tie_wins: bool = False


@dataclass(frozen=True)
class Result:
    han: int
    fu: int
    payments: tuple
    base_total: int
    income: int
    opponent_loss: int
    gap_closed: int


def generate_situation(rng):
    dealers = []
    if 双方子:
        dealers.extend(("其他人", "其他人"))
    if 对方亲:
        dealers.append("上一位")
    if 自己亲:
        dealers.append("自己")
    if not dealers:
        raise ValueError("双方子、对方亲、自己亲至少需要开启一项。")
    situation = Situation(
        gap=0,
        dealer=rng.choice(dealers),
        deposits=rng.choices(range(4), weights=场供权重)[0],
        honba=rng.choices(range(3), weights=本场权重)[0],
        tie_wins=同点算逆转,
    )
    minimum_gap = 1000
    if ((situation.deposits or situation.honba)
            and rng.random() < 加点局面提高难度概率):
        # 先确定身份和加点，再在合适的点差中等概率抽取，保留庄家概率。
        # 让1番30符在三种方式下都不足以逆转；同点不算逆转时追平也不够。
        minimum_gap = max(minimum_gap, max(
            calculate(situation, method, 1, 30).gap_closed for method in 和牌方式
        ) + (100 if situation.tie_wins else 0))
    return Situation(
        gap=rng.randint(minimum_gap // 100, 100) * 100,
        dealer=situation.dealer,
        deposits=situation.deposits,
        honba=situation.honba,
        tie_wins=situation.tie_wins,
    )


def valid_combination(han, fu, method):
    # 25符只能是七对子，自摸至少3番；30、40符至少1番。
    return fu in 符数范围 and (3 if fu == 25 and method == "自摸"
                              else 2 if fu == 25 else 1) <= han <= 13


def calculate(situation, method, han, fu):
    if method not in 和牌方式 or not valid_combination(han, fu, method):
        raise ValueError("无效的和牌方式或番符组合")
    own_dealer = situation.dealer == "自己"
    tsumo = method == "自摸"
    payments = score(own_dealer, tsumo, fu, han)
    if tsumo:
        base_total = payments[0] * 3 if own_dealer else payments[0] * 2 + payments[1]
        opponent_loss = (payments[0] if own_dealer or situation.dealer != "上一位"
                         else payments[1]) + situation.honba * 100
    else:
        base_total = payments[0]
        opponent_loss = base_total + situation.honba * 300 if method == "直击" else 0
    income = base_total + situation.honba * 300 + situation.deposits * 1000
    return Result(han, fu, payments, base_total, income, opponent_loss,
                  income + opponent_loss)


def wins(situation, result):
    return (result.gap_closed >= situation.gap if situation.tie_wins
            else result.gap_closed > situation.gap)


def minimum_answers(situation, method):
    candidates = [calculate(situation, method, han, fu)
                  for han in range(1, 14) for fu in 符数范围
                  if valid_combination(han, fu, method)]
    successful = [result for result in candidates if wins(situation, result)]
    minimum = min(result.base_total for result in successful)
    return [result for result in successful if result.base_total == minimum]


def parse_answer(value):
    normalized = value.strip().lower()
    for name, han, aliases in 点数等级:
        if normalized == name or normalized in aliases:
            return han, 30  # 限界点数无需算符，用30符作为统一表示。
    parts = re.split(r"[\s,，、/]+", value.strip())
    if len(parts) != 2 or any(not re.fullmatch(r"[0-9]+", part) for part in parts):
        raise ValueError("请输入‘番数 符数’（如3 40），或满贯/M、跳满/T/H、倍满/B、三倍满/S。")
    return tuple(map(int, parts))


def format_answers(answers):
    combinations = {(answer.han, answer.fu) for answer in answers}
    for name, han, aliases in 点数等级:
        if (han, 30) in combinations:
            return f"{name}（{'/'.join(alias.upper() for alias in aliases)}）"
    return " / ".join(f"{answer.han} {answer.fu}" for answer in answers)


def hand_text(result):
    if result.han >= 13:
        return "累计役满"
    for name, han, _ in reversed(点数等级):
        if result.han >= han or (han == 5 and result.han == 4 and result.fu == 40):
            return name
    return f"{result.han}番{result.fu}符"


def points_text(situation, method, result):
    if method != "自摸":
        return f"荣和{result.base_total}点"
    if situation.dealer == "自己":
        return f"{result.payments[0]}点 all，合计{result.base_total}点"
    return (f"子家各付{result.payments[0]}、亲家付{result.payments[1]}，"
            f"合计{result.base_total}点")


def explain(situation, method, result):
    print(f"  {hand_text(result)}：{points_text(situation, method, result)}。")
    print(f"  你获得{result.base_total}＋本场{300 * situation.honba}"
          f"＋场供{1000 * situation.deposits}＝{result.income}点；"
          f"上一位损失{result.opponent_loss}点。")
    margin = result.gap_closed - situation.gap
    if margin > 0:
        outcome = f"反超{margin}点"
    elif margin == 0:
        outcome = "同点，按设定逆转" if situation.tie_wins else "仅追平，不能逆转"
    else:
        outcome = f"仍落后{-margin}点"
    print(f"  点差缩小{result.gap_closed}点，{outcome}。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-n", "--count", type=int, help="局面数，每组练习三种和牌方式，默认不限")
    parser.add_argument("--seed", type=int, help="随机种子")
    args = parser.parse_args()
    if args.count is not None and args.count < 1:
        parser.error("局面数必须大于0")
    if not (双方子 or 对方亲 or 自己亲):
        parser.error("双方子、对方亲、自己亲至少需要开启一项。")
    rng = random.Random(args.seed)
    total = correct = rounds = 0
    print("AL逆转条件练习（四人麻将，不采用切上满贯）。")
    print("只考虑25、30、40符，按最低和牌点数作答；同分的有效番符组合都接受。")
    print(f"同点{'算' if 同点算逆转 else '不算'}逆转；不要求本局结束，只计算这次和牌后的顺位。")
    print("番数包含自摸等全部加番；场供是已经在桌上的立直棒，不需再扣自己的立直费。")
    print("输入‘番数 符数’，例如：3 40；也可输入满贯/M、跳满/T/H、倍满/B、三倍满/S。")
    print("字母不区分大小写；输入q退出。\n")
    try:
        while args.count is None or rounds < args.count:
            situation = generate_situation(rng)
            rounds += 1
            print(f"第{rounds}组：你落后上一位{situation.gap}点；"
                  f"{'你是亲家' if situation.dealer == '自己' else '上一位是亲家' if situation.dealer == '上一位' else '你与上一位都是子家'}；"
                  f"场供{situation.deposits}根（{1000 * situation.deposits}点），{situation.honba}本场。")
            for method in 和牌方式:
                answers = minimum_answers(situation, method)
                while True:
                    value = input(f"{method}最小需要（番 符／等级）：").strip()
                    if value.lower() in ("q", "quit", "exit", "退出"):
                        return
                    try:
                        han, fu = parse_answer(value)
                    except ValueError as error:
                        print(error)
                        continue
                    break
                total += 1
                if any((han, fu) == (answer.han, answer.fu) for answer in answers):
                    correct += 1
                    print("答对了！")
                else:
                    print("答错了，正确答案：" + format_answers(answers))
                    explain(situation, method, answers[0])
                    if valid_combination(han, fu, method):
                        submitted = calculate(situation, method, han, fu)
                        if wins(situation, submitted):
                            print("  你的答案也能逆转，但超过了最低需要的点数。")
                        else:
                            print("  你的答案未达到逆转条件：")
                            explain(situation, method, submitted)
                    else:
                        print("  你的番符组合不在练习范围内或不能成立（25符荣和至少2番，自摸至少3番）。")
                print()
    except (EOFError, KeyboardInterrupt):
        print()
    finally:
        print(f"练习结束：答对{correct}/{total}题。")


if __name__ == "__main__":
    main()
