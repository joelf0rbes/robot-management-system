# Valid Coordinates Logic
def is_valid_coordinates(x: int, y: int):
    if x < 0 or x > 20 or y < 0 or y > 20:
        return False
    return True


# Test 1: Normal valid coordinates
def test_valid_coordinates():
    # Arrange
    good_x, good_y = 10, 10

    # Act (Run the function)
    result = is_valid_coordinates(good_x, good_y)

    # Assert (Check the outcomes)
    assert result is True


# Test 2: Coordinates outside range
def test_invalid_coordinates():
    # Arrange
    bad_x, bad_y = 50, -7

    # Act
    result = is_valid_coordinates(bad_x, bad_y)

    # Assert
    assert result is False


# Test 3: Lower boundary
def test_lower_boundary():
    # Arrange
    lower_x, lower_y = 0, 0

    # Act
    result = is_valid_coordinates(lower_x, lower_y)

    # Assert
    assert result is True


# Test 4: Upper boundary
def test_upper_boundary():
    assert is_valid_coordinates(20, 20) is True


# Test 5: Negative x coordinate
def test_negative_x():
    assert is_valid_coordinates(-1, 10) is False


# Test 6: Negative y coordinate
def test_negative_y():
    assert is_valid_coordinates(10, -1) is False


# Test 7: Coordinates above maximum
def test_above_maximum():
    assert is_valid_coordinates(21, 21) is False


# Valid Integer Coordinates Logic
def is_valid_coordinates_int(x, y):
    if not isinstance(x, int) or not isinstance(y, int):
        return False

    if x < 0 or x > 20 or y < 0 or y > 20:
        return False

    return True


# Test 8: String x Coordinate
def test_string_x():
    assert is_valid_coordinates_int("a", 10) is False


# Test 9: String y Coordinate
def test_string_y():
    assert is_valid_coordinates_int(10, "b") is False


# Test 10: Float x Coordinate
def test_float_x():
    assert is_valid_coordinates_int(4.8, 18) is False


# Test 11: Float y Coordinate
def test_float_y():
    assert is_valid_coordinates_int(10, 0.7) is False


# Test 12: Normal Valid Int Coordinates
def test_int_coordinates():
    assert is_valid_coordinates_int(7, 8) is True
