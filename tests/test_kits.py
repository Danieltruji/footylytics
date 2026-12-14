from footylytics.teams.kits import colour_name


def test_kit_colours_get_plain_names():
    assert colour_name([235, 235, 230]) == "White"
    assert colour_name([20, 22, 28]) == "Black"
    assert colour_name([40, 50, 110]) == "Navy"
    assert colour_name([200, 240, 60]) == "Green"      # neon green kit
    assert colour_name([200, 30, 40]) == "Red"
    assert colour_name([150, 150, 152]) == "Grey"
    assert colour_name([101, 113, 115]) == "Navy"      # 2e57b9's navy under stadium light
