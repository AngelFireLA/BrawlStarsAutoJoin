import os
import sys
import time

import cv2
sys.path.append(os.path.abspath('/'))

orig_screen_width, orig_screen_height = 1920, 1080

states_path = r"./images/states/"


def is_template_in_region(image, template_path, region, threshold=0.7):
    current_height, current_width = image.shape[:2]
    orig_x, orig_y, orig_width, orig_height = region
    width_ratio, height_ratio = current_width / orig_screen_width, current_height / orig_screen_height

    new_x, new_y = int(orig_x * width_ratio), int(orig_y * height_ratio)
    new_width, new_height = int(orig_width * width_ratio), int(orig_height * height_ratio)
    cropped_image = image[new_y:new_y + new_height, new_x:new_x + new_width]
    current_height, current_width = image.shape[:2]
    loaded_template = load_template(template_path, current_width, current_height)
    result = cv2.matchTemplate(cropped_image, loaded_template,
                               cv2.TM_CCOEFF_NORMED)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
    return max_val > threshold

cached_templates = {}
def load_template(image_path, width, height):
    if image_path in cached_templates:
        return cached_templates[image_path]
    current_width_ratio, current_height_ratio = width / orig_screen_width, height / orig_screen_height
    image = cv2.imread(image_path)
    orig_height, orig_width = image.shape[:2]
    resized_image = cv2.resize(image, (int(orig_width * current_width_ratio), int(orig_height * current_height_ratio)))
    resized_colored_image = cv2.cvtColor(resized_image, cv2.COLOR_BGR2RGB)
    cached_templates[image_path] = resized_colored_image
    return resized_colored_image

def quit_shop(wc):
    wc.click(100*wc.width_ratio, 60*wc.height_ratio)

def find_template_center(main_img, template, threshold=0.8):

    main_image_cv = cv2.cvtColor(main_img, cv2.COLOR_RGB2GRAY)
    if len(template.shape) == 3 and template.shape[2] == 3:
        template_cv = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
    else:
        template_cv = template
    w, h = template_cv.shape[::-1]

    # Perform template matching
    result = cv2.matchTemplate(main_image_cv, template_cv, cv2.TM_CCOEFF_NORMED)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

    # Check if the match is found based on a threshold value
    if max_val >= threshold:
        center_x = max_loc[0] + w // 2
        center_y = max_loc[1] + h // 2

        return center_x, center_y
    else:
        return False

def click_star_drop(wc, drop_type="regular"):
    if drop_type in ["angelic", "demonic"]:
        wc.press("proceed", 5)
    else:
        for _ in range(8):
            wc.press("proceed", 0.05)
            time.sleep(0.1)



def close_pop_up(wc):
    screenshot = wc.screenshot()
    close_pop_up_icon = cached_templates['images/close_popup.png']
    popup_location = find_template_center(screenshot, close_pop_up_icon)
    if popup_location:
        wc.click(*popup_location)


def get_in_game_state(image):
    if is_in_team(image): return "in_team"
    if is_in_lobby(image): return "lobby"
    if is_in_shop(image): return "shop"
    if is_in_offer_popup(image): return "popup"

    if is_in_brawl_pass(image) or is_in_star_road(image):
        return "shop"

    star_drop_type = is_in_star_drop(image)
    if star_drop_type:
        return f"star_drop_{star_drop_type}"

    return "unknown"


def is_in_shop(image) -> bool:
    return is_template_in_region(image, 'images/powerpoint.png', [1000, 5, 80, 80])


def is_in_offer_popup(image) -> bool:
    return is_template_in_region(image, 'images/close_popup.png', [1740, 140, 140, 100])


def is_in_lobby(image) -> bool:
    return is_template_in_region(image, 'images/lobby_menu.png', [1790, 20, 75, 65])

def is_in_team(image) -> bool:
    return is_template_in_region(image, 'images/in_team.png', [1575, 5, 200, 100])


def is_in_brawl_pass(image):
    return is_template_in_region(image, 'images/brawl_pass_house.PNG', [1750, 0, 169, 100])


def is_in_star_road(image):
    return is_template_in_region(image, "images/go_back_arrow.png", [0, 0, 175, 110])


def is_in_star_drop(image):
    region = [790, 350, 350, 350]
    if is_template_in_region(image, "images/star_drop.png", region):
        return "regular"
    if is_template_in_region(image, "images/angelic_star_drop.png", region):
        return "angelic"
    if is_template_in_region(image, "images/demonic_star_drop.png", region):
        return "demonic"
    return False


def get_state(screenshot):
    state = get_in_game_state(screenshot)
    return state
