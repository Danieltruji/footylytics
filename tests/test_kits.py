from footylytics.teams.kits import colour_name


def test_kit_colours_get_plain_names():
    assert colour_name([235, 235, 230]) == "White"
    assert colour_name([20, 22, 28]) == "Black"
    assert colour_name([40, 50, 110]) == "Navy"
    assert colour_name([200, 240, 60]) == "Green"      # neon green kit
    assert colour_name([200, 30, 40]) == "Red"
    assert colour_name([150, 150, 152]) == "Grey"
    assert colour_name([101, 113, 115]) == "Navy"      # 2e57b9's navy under stadium light


def test_red_kits_under_stadium_light_are_red_not_orange():
    """Measured shirt colours from three Bundesliga clips; real orange kits sit around 25-35 deg."""
    assert colour_name([158, 91, 66]) == "Red"        # 0bfacc_0, floodlit (16 deg)
    assert colour_name([185, 111, 96]) == "Red"       # 121364_0 (10 deg)
    assert colour_name([101, 84, 78]) == "Maroon"     # 573e61_0, dark red (16 deg)
    assert colour_name([230, 120, 30]) == "Orange"    # a real orange (28 deg)
