from ripple.train import should_stop


def cps(*pairs):
    return [dict(step=s, dev=d) for s, d in pairs]


def test_keeps_going_while_improving():
    assert should_stop(cps((9, .37), (20, .40), (30, .45)), base=.21) is None


def test_stops_after_two_checkpoints_without_gain():
    assert should_stop(cps((9, .37), (20, .45), (30, .44), (40, .45)), base=.21)


def test_one_flat_checkpoint_is_not_enough():
    assert should_stop(cps((9, .37), (20, .45), (30, .44)), base=.21) is None


def test_stops_when_close_to_untrained_score():
    assert should_stop(cps((9, .37), (20, .24)), base=.21)


def test_floor_waits_until_step_20():
    assert should_stop(cps((10, .24),), base=.21) is None


def test_unscored_checkpoints_are_ignored():
    assert should_stop(cps((9, None),), base=.21) is None


def test_escalate_penalty_only_changes_premature_escalation():
    from ripple.grader import Grade
    from ripple.train import train_reward
    assert train_reward(Grade(0.0, "escalated although a repair exists", "escalate"), 0.25) == -0.25
    assert train_reward(Grade(0.0, "escalated although a repair exists", "escalate")) == 0.0
    assert train_reward(Grade(1.0, "working exception", "escalate"), 0.25) == 1.0
    assert train_reward(Grade(0.0, "breaks 1 rule(s), first x", "repair", 2), 0.25) == 0.0
    assert train_reward(Grade(0.3, "valid, 1 extra change(s)", "repair", 3), 0.25) == 0.3
