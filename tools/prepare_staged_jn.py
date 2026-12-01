#!/usr/bin/env python3
import glob
import os
import re
import shutil

ROOT = "/home/im_komod/.gemini/antigravity/scratch/just-natsuki-android-port"
UNO_GAME = os.path.join(ROOT, "ref_android/unofficial_repo/NatsukiModDev-Unofficial-Android-master/game")
UPS_GAME = os.path.join(ROOT, "upstream_jn/jn-1.3.5/game")
OUTFITS_SRC = os.path.join(ROOT, "upstream_outfits/jno-1.3.1")
RG_FONTS = os.path.join(ROOT, "ref_rg_ru/unpacked/fonts/gui/font")
MAS_FONTS = "/home/im_komod/.gemini/antigravity/scratch/mas-android-port/SRC/staged_mas/game/mod_assets/font"
STAGED = os.path.join(ROOT, "staged_jn")
STAGED_GAME = os.path.join(STAGED, "game")


def strip_utf8_coding_headers(py_dir):
    for root, _, files in os.walk(py_dir):
        for fn in files:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(root, fn)
            raw = open(p, "rb").read()
            if b"coding" not in raw[:256]:
                continue
            text = raw.decode("utf-8", "replace")
            lines = text.splitlines(True)
            new_lines = []
            changed = False
            for idx, line in enumerate(lines):
                if idx < 5:
                    norm = line.lstrip("\ufeff").strip().lower()
                    if norm.startswith("#") and ("coding:" in norm or "coding=" in norm) and ("utf-8" in norm or "utf8" in norm or "utf_8" in norm):
                        changed = True
                        continue
                new_lines.append(line)
            if changed:
                open(p, "wb").write("".join(new_lines).encode("utf-8"))


def patch_file(rel_path, transform_fn):
    p = os.path.join(STAGED_GAME, rel_path)
    txt = open(p, "r", encoding="utf-8").read().replace("\r\n", "\n")
    new_txt = transform_fn(txt)
    if new_txt == txt:
        raise RuntimeError("Patch made no changes to " + rel_path)
    open(p, "w", encoding="utf-8", newline="\n").write(new_txt)


def patch_definitions(txt):
    txt = txt.replace('default end_letter_gender = "o"\n', "")
    cyr = 'u"АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя"'
    old_allow = 'DEFAULT_ALPHABETICAL_ALLOW_VALUES = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-\' "'
    assert old_allow in txt
    txt = txt.replace(
        old_allow,
        'DEFAULT_ALPHABETICAL_ALLOW_VALUES = u"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-\' " + ' + cyr
    )
    txt = txt.replace(
        "return list(store.player)[0]",
        'return list(unicode(store.player))[0] if store.player else u""'
    )
    txt = txt.replace(
        "player_final = list(store.player)[len(store.player) - 1]\n        for i in range(repeat_times):\n            player_final += list(store.player)[len(store.player) - 1]",
        'plist = list(unicode(store.player or u""))\n        if not plist:\n            return u""\n        player_final = plist[-1]\n        for i in range(repeat_times):\n            player_final += plist[-1]'
    )
    return txt


def patch_activity(txt):
    old_block = """    from plyer import notification
    import sys"""
    new_block = """    try:
        from plyer import notification
    except Exception:
        notification = None
    import sys"""
    assert old_block in txt
    txt = txt.replace(old_block, new_block, 1)

    old_mac = """    elif renpy.macintosh:
        ACTIVITY_SYSTEM_ENABLED = False"""
    new_mac = """    elif renpy.macintosh:
        ACTIVITY_SYSTEM_ENABLED = False

    elif renpy.android:
        ACTIVITY_SYSTEM_ENABLED = False"""
    assert old_mac in txt
    txt = txt.replace(old_mac, new_mac, 1)

    # Make getJNWindowActive query JnBridge on Android
    old_active = """    def getJNWindowActive():
        \"\"\"
        Returns True if the currently active window is the JN game window, otherwise False.
        \"\"\"
        return getCurrentWindowName() == store.config.window_title"""
    new_active = """    def getJNWindowActive():
        \"\"\"
        Returns True if the currently active window is the JN game window, otherwise False.
        \"\"\"
        if renpy.android:
            try:
                from jnius import autoclass
                JnBridge = autoclass('org.renpy.android.JnBridge'.encode('utf-8'))
                return bool(JnBridge.isJnWindowFocused())
            except Exception:
                return True
        return getCurrentWindowName() == store.config.window_title"""
    assert old_active in txt
    txt = txt.replace(old_active, new_active, 1)

    # Ensure UTF-8 bytes and Russian title on Android desktop notification
    old_notif = """                NotificationWorker.showDesktopNotification(
                    "Natsuki",
                    message,
                    (renpy.config.gamedir + '/mod_assets/jnlogo.ico')
                )"""
    new_notif = """                _title = store.n_name if hasattr(store, "n_name") else "Natsuki"
                if isinstance(_title, unicode):
                    _title = _title.encode("utf-8")
                _msg = message.encode("utf-8") if isinstance(message, unicode) else str(message)
                NotificationWorker.showDesktopNotification(
                    _title,
                    _msg,
                    (renpy.config.gamedir + '/mod_assets/jnlogo.png')
                )"""
    assert old_notif in txt
    txt = txt.replace(old_notif, new_notif, 1)
    return txt


def patch_preferences(txt):
    txt = txt.replace(
        "default persistent._jn_scw = True",
        "default persistent._jn_scw = False"
    )
    old_freq = '''        return {
            0: "Never",
            1: "Rarely",
            2: "Sometimes",
            3: "Frequent",
            4: "Often",
        }.get(store.persistent.jn_natsuki_random_topic_frequency)'''
    assert old_freq in txt
    txt = txt.replace(
        old_freq,
        '''        return {
            0: __("Never"),
            1: __("Rarely"),
            2: __("Sometimes"),
            3: __("Frequent"),
            4: __("Often"),
        }.get(store.persistent.jn_natsuki_random_topic_frequency, __("Sometimes"))'''
    )
    return txt


def patch_input_additions(txt):
    txt = txt.replace(
        "    import pygame\n    pygame.scrap.init()",
        "    import pygame\n    try:\n        pygame.scrap.init()\n    except Exception:\n        pass"
    )
    txt = txt.replace(
        "pygame.scrap.put(pygame.SCRAP_TEXT,selected)",
        "try:\n            pygame.scrap.put(pygame.SCRAP_TEXT,selected)\n        except Exception:\n            pass"
    )
    txt = txt.replace(
        "pygame.scrap.put(pygame.SCRAP_TEXT,cut)",
        "try:\n            pygame.scrap.put(pygame.SCRAP_TEXT,cut)\n        except Exception:\n            pass"
    )
    txt = txt.replace(
        "paste = pygame.scrap.get(pygame.SCRAP_TEXT)",
        'try:\n            paste = pygame.scrap.get(pygame.SCRAP_TEXT) or ""\n        except Exception:\n            paste = ""'
    )
    return txt


def patch_screens(txt):
    old_lang = '''                vbox:
                    style_prefix "radio"
                    label _("Language")

                    # Real languages should go alphabetical order by English name.
                    textbutton "English" text_font "mod_assets/fonts/natsuki.ttf" action [Language(None), SetField(persistent, "language", "english"), Show("dialog", message="It is recommended to restart to apply the changes.", ok_action=Hide("dialog"))]
                    textbutton "Español" text_font "mod_assets/fonts/natsuki.ttf" action [Language("spanish"), SetField(persistent, "language", "spanish"), Show("dialog", message="Se recomienda reiniciar el juego\\npara aplicar los cambios.", ok_action=Hide("dialog"))]'''
    new_lang = '''                vbox:
                    style_prefix "radio"
                    label _("Language")

                    textbutton "Русский":
                        text_font "tl/russian/fonts/Rotonda.ttf"
                        selected (getattr(persistent, "language", None) == "russian" or renpy.game.preferences.language == "russian")
                        action Function(jn_switch_language, "russian")
                    textbutton "English":
                        text_font "mod_assets/fonts/natsuki.ttf"
                        selected (getattr(persistent, "language", None) != "russian" and renpy.game.preferences.language != "russian")
                        action Function(jn_switch_language, "english")'''
    assert old_lang in txt
    txt = txt.replace(old_lang, new_lang, 1)

    # Hide GitHub button cleanly on Android / keep desktop only and add Credits button
    txt = txt.replace(
        'textbutton _("GitHub") action OpenURL(jn_globals.LINK_JN_GITHUB)',
        'textbutton (u"Кредиты" if jn_is_ru() else "Credits") action [ShowMenu("about"), SensitiveIf(renpy.get_screen("about") == None)]\n        if renpy.variant("pc"):\n            textbutton _("GitHub") action OpenURL(jn_globals.LINK_JN_GITHUB)'
    )
    old_about = '''screen about():

    tag menu

    ## This use statement includes the game_menu screen inside this one. The
    ## vbox child is then included inside the viewport inside the game_menu
    ## screen.
    use game_menu(_("About"), scroll="viewport"):

        style_prefix "about"

        vbox:

            label "[config.name!t]"
            text _("Version [config.version!t]\\n")

            ## gui.about is usually set in options.rpy.
            if gui.about:
                text "[gui.about!t]\\n"

            text _("Made with {a=https://www.renpy.org/}Ren'Py{/a} [renpy.version_only].\\n\\n[renpy.license!t]")


## This is redefined in options.rpy to add text to the about screen.
define gui.about = ""


style about_label is gui_label
style about_label_text is gui_label_text
style about_text is gui_text

style about_label_text:
    size gui.label_text_size'''
    new_about = '''screen about():

    tag menu

    use game_menu((u"Кредиты" if jn_is_ru() else "Credits"), scroll="viewport"):

        style_prefix "about"

        vbox:
            spacing 10

            label "[config.name!t]"
            text (u"Версия [config.version!t] (Android RU Port)\\n" if jn_is_ru() else "Version [config.version!t] (Android RU Port)\\n")

            if jn_is_ru():
                text u"{b}Порт и русская локализация:{/b}"
                text u"Владелец и автор порта: {a=https://t.me/Q_Qmod}@Q_Qmod{/a}"
                text u"Telegram-канал с портами: {a=https://t.me/frostbyteport}@frostbyteport{/a}"
                text u"Портирован и русифицирован мод был автором @Q_Qmod, телеграм-канал @frostbyteport. Рекомендуем зайти: {a=https://t.me/frostbyteport}https://t.me/frostbyteport{/a}\\n"
            else:
                text "{b}Android Port & Russian Localization:{/b}"
                text "Owner & port author: {a=https://t.me/Q_Qmod}@Q_Qmod{/a}"
                text "Telegram channel with ports: {a=https://t.me/frostbyteport}@frostbyteport{/a}"
                text "Ported and localized by @Q_Qmod, Telegram channel @frostbyteport. Join us: {a=https://t.me/frostbyteport}https://t.me/frostbyteport{/a}\\n"

            hbox:
                spacing 14
                textbutton ("Открыть @frostbyteport" if jn_is_ru() else "Open @frostbyteport"):
                    background "#BE185D"
                    hover_background "#DB2777"
                    padding (16, 10)
                    text_font "DejaVuSans.ttf"
                    text_size 18
                    text_color "#FFFFFF"
                    action OpenURL("https://t.me/frostbyteport")
                textbutton ("@Q_Qmod" if jn_is_ru() else "@Q_Qmod"):
                    background "#4D1D37"
                    hover_background "#752A54"
                    padding (16, 10)
                    text_font "DejaVuSans.ttf"
                    text_size 18
                    text_color "#FFFFFF"
                    action OpenURL("https://t.me/Q_Qmod")

            null height 10

            if jn_is_ru():
                text u"{b}Оригинальный мод:{/b}\\nJust Natsuki v1.3.5 + Outfit Pack v1.3.1 (Just Natsuki Dev Team, RaionArt).\\nФанатский мод для Doki Doki Literature Club (Team Salvato).\\n"
            else:
                text "{b}Original Mod:{/b}\\nJust Natsuki v1.3.5 + Outfit Pack v1.3.1 (Just Natsuki Dev Team, RaionArt).\\nDoki Doki Literature Club fan mod (Team Salvato).\\n"

            ## gui.about is usually set in options.rpy.
            if gui.about:
                text "[gui.about!t]\\n"

            text _("Made with {a=https://www.renpy.org/}Ren'Py{/a} [renpy.version_only].\\n\\n[renpy.license!t]")


## This is redefined in options.rpy to add text to the about screen.
define gui.about = ""


style about_label is gui_label
style about_label_text is gui_label_text
style about_text is gui_text

style about_label_text:
    font "gui/font/RifficFree-Bold.ttf"
    size gui.label_text_size
    color "#ffffff"
    outlines [(3, "#b59", 0, 0)]

style about_text:
    font "DejaVuSans.ttf"
    size 18
    color "#FFF0F6"
    outlines [(2, "#000000aa", 0, 0)]'''
    txt = txt.replace(old_about, new_about, 1)

    # Fix slider labels cleanly (use __() so .format() runs after translation!)
    for orig, repl in [
        ('label _(__("Random chatter: {0}").format(jn_preferences.random_topic_frequency.getRandomTopicFrequencyDescription()))',
         'label (__("Random chatter: {0}").format(jn_preferences.random_topic_frequency.getRandomTopicFrequencyDescription()))'),
        ('label _(__("Sunrise: {0}AM").format(jn_locations.getHourFromSunriseSunsetValue(persistent._jn_sunrise_setting)))',
         'label (__("Sunrise: {0}AM").format(jn_locations.getHourFromSunriseSunsetValue(persistent._jn_sunrise_setting)))'),
        ('label _(__("Sunset: {0}PM").format(jn_locations.getHourFromSunriseSunsetValue(persistent._jn_sunset_setting)))',
         'label (__("Sunset: {0}PM").format(jn_locations.getHourFromSunriseSunsetValue(persistent._jn_sunset_setting)))'),
        ('label _(__("Music Volume: {0}%").format(int(preferences.get_volume("music") * 100)))',
         'label (__("Music Volume: {0}%").format(int(preferences.get_volume("music") * 100)))'),
        ('label _(__("Sound Volume: {0}%").format(int(preferences.get_volume("sfx") * 100)))',
         'label (__("Sound Volume: {0}%").format(int(preferences.get_volume("sfx") * 100)))'),
    ]:
        txt = txt.replace(orig, repl)

    # Fix checkbox/radio wrapping and overlap in Russian preferences
    txt = txt.replace(
        '''style pref_vbox:
    xsize 225

style radio_vbox:
    spacing gui.pref_button_spacing

style radio_button:
    properties gui.button_properties("radio_button")
    foreground "mod_assets/buttons/check_[prefix_]foreground.png"

style radio_button_text:
    properties gui.button_text_properties("radio_button")
    font "gui/font/Halogen.ttf"
    color "#e2d1d1"
    hover_color "#FF8ED0"
    outlines [(2, "#000000aa", 0, 0)]

style check_vbox:
    spacing gui.pref_button_spacing

style check_button:
    properties gui.button_properties("check_button")
    foreground "mod_assets/buttons/check_[prefix_]foreground.png"

style check_button_text:
    properties gui.button_text_properties("check_button")
    font "gui/font/Halogen.ttf"
    color "#e2d1d1"
    hover_color "#FF8ED0"
    outlines [(2, "#000000aa", 0, 0)]''',
        '''style pref_vbox:
    xsize 235

style radio_vbox:
    spacing gui.pref_button_spacing

style radio_button:
    properties gui.button_properties("radio_button")
    ysize None
    foreground "mod_assets/buttons/check_[prefix_]foreground.png"

style radio_button_text:
    properties gui.button_text_properties("radio_button")
    font "gui/font/Halogen.ttf"
    size 19
    color "#e2d1d1"
    hover_color "#FF8ED0"
    outlines [(2, "#000000aa", 0, 0)]

style check_vbox:
    spacing 10

style check_button:
    properties gui.button_properties("check_button")
    ysize None
    foreground "mod_assets/buttons/check_[prefix_]foreground.png"

style check_button_text:
    properties gui.button_text_properties("check_button")
    font "gui/font/Halogen.ttf"
    size 19
    color "#e2d1d1"
    hover_color "#FF8ED0"
    outlines [(2, "#000000aa", 0, 0)]'''
    )

    # Dynamic display translation in categorized_menu so language switch works immediately
    txt = txt.replace(
        '$ display_text = "{i}[button_name]{/i}" if has_unseen else button_name',
        '$ _btn_tr = __(button_name)\n                        $ display_text = (u"{i}%s{/i}" % _btn_tr) if has_unseen else _btn_tr'
    )
    txt = txt.replace(
        '$ display_text = _topic.prompt if (_topic.shown_count > 0 or _topic.nat_says) else "{i}[_topic.prompt]{/i}"',
        '$ _prompt_tr = __(_topic.prompt)\n                            $ display_text = _prompt_tr if (_topic.shown_count > 0 or _topic.nat_says) else (u"{i}%s{/i}" % _prompt_tr)'
    )

    # Dynamic translation in scrollable_choice_menu
    txt = txt.replace(
        'text "[menu_caption]" style "hkbd_label" pos(1280 - (40 + option_width), 20)',
        'text __(menu_caption) style "hkbd_label" pos(1280 - (40 + option_width), 20)'
    )
    txt = txt.replace(
        'textbutton last_item[0]:',
        'textbutton __(last_item[0]):'
    )
    txt = txt.replace(
        'for prompt, _value in items:\n                        textbutton prompt:\n                            id prompt',
        'for prompt, _value in items:\n                        textbutton __(prompt):\n                            id prompt'
    )

    # Allow Cyrillic in name_input
    old_name_input = 'allow "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"'
    assert old_name_input in txt
    txt = txt.replace(
        old_name_input,
        'allow jn_globals.DEFAULT_ALPHABETICAL_ALLOW_VALUES'
    )
    return txt


def patch_script_ch30(txt):
    # Skip online update check on Android
    txt = txt.replace(
        "jn_utils.fireAndForgetFunction(jn_data_migrations.checkCurrentVersionIsLatest)",
        "if not renpy.android:\n            jn_utils.fireAndForgetFunction(jn_data_migrations.checkCurrentVersionIsLatest)"
    )
    # Localize default Natsuki speaker name while keeping persistent nickname canonical
    txt = txt.replace(
        "        # Assign Natsuki and player nicknames\n        if Natsuki.isEnamored(higher=True) and persistent._jn_nicknames_natsuki_allowed and persistent._jn_nicknames_natsuki_current_nickname:\n            n_name = persistent._jn_nicknames_natsuki_current_nickname",
        "        # Assign Natsuki and player nicknames\n        if Natsuki.isEnamored(higher=True) and persistent._jn_nicknames_natsuki_allowed and persistent._jn_nicknames_natsuki_current_nickname:\n            n_name = persistent._jn_nicknames_natsuki_current_nickname\n        jn_sync_n_name()"
    )
    # Sort player_select_topic by translated prompt
    txt = txt.replace(
        "_topics.sort(key=lambda topic: topic.prompt)",
        "_topics.sort(key=lambda topic: __(topic.prompt))"
    )
    # Translate farewell_menu and extras_menu options at display time
    txt = txt.replace(
        "available_farewell_options.sort(key = lambda option: option[0])\n        available_farewell_options.append((__(\"Goodbye.\"), \"farewell_start\"))",
        "available_farewell_options = [(__ (opt[0]), opt[1]) for opt in available_farewell_options]\n        available_farewell_options.sort(key = lambda option: option[0])\n        available_farewell_options.append((__(\"Goodbye.\"), \"farewell_start\"))"
    )
    txt = txt.replace(
        'available_farewell_options.append(("Goodbye.", "farewell_start"))',
        'available_farewell_options.append((__("Goodbye."), "farewell_start"))'
    )
    txt = txt.replace(
        'call screen scrollable_choice_menu(available_farewell_options, ("Go back", None))',
        'call screen scrollable_choice_menu(available_farewell_options, (__("Go back"), None))'
    )
    txt = txt.replace(
        "avaliable_extras_options.append((extras_option.option_name, extras_option.jump_label))",
        "avaliable_extras_options.append((__(extras_option.option_name), extras_option.jump_label))"
    )
    txt = txt.replace(
        'call screen scrollable_choice_menu(avaliable_extras_options, ("Nevermind.", None))',
        'call screen scrollable_choice_menu(avaliable_extras_options, (__("Nevermind."), None))'
    )
    return txt


def patch_script_poems(txt):
    # Ensure poem bodies are also translated dynamically in poem_view screen AND wrapped cleanly
    txt = txt.replace(
        '''    viewport id "poem_viewport":
        child_size (710, None)
        xysize(600,600)
        mousewheel True
        draggable True
        xanchor 0
        ypos 100
        xpos 360
        has vbox
        text "[poem.display_name]" style "poem_title" text_align 0.5
        null height 50
        hbox:
            xsize 600
            box_wrap True
            null height 60
            text "[poem.poem]" style "poem_text" size poem.font_size text_align poem.text_align''',
        '''    $ _poem_title_tr = __(poem.display_name)
    $ _poem_body_tr = __(poem.poem)
    viewport id "poem_viewport":
        child_size (710, None)
        xysize(600,600)
        mousewheel True
        draggable True
        xanchor 0
        ypos 100
        xpos 360
        has vbox
        text _poem_title_tr style "poem_title" text_align 0.5
        null height 50
        hbox:
            xsize 600
            box_wrap True
            null height 60
            text _poem_body_tr style "poem_text" size poem.font_size text_align poem.text_align'''
    )
    txt = txt.replace(
        '''    vbox:
        xpos 1056
        ypos 10
        textbutton _("Done"):''',
        '''    vbox:
        xpos 1056
        ypos 640
        textbutton _("Done"):'''
    )
    return txt


def patch_script_blackjack(txt):
    txt = txt.replace(
        'text "[n_name]: {0}".format(persistent._jn_blackjack_natsuki_wins) style "blackjack_note_text"',
        'text _("{0}: {1}").format(n_name, persistent._jn_blackjack_natsuki_wins) style "blackjack_note_text"'
    )
    txt = txt.replace(
        'text "[player]: {0}".format(persistent._jn_blackjack_player_wins) style "blackjack_note_text"',
        'text _("{0}: {1}").format(player, persistent._jn_blackjack_player_wins) style "blackjack_note_text"'
    )
    txt = txt.replace(
        'text "[player]: {0}".format(jn_blackjack._getHandSum(True)) style "categorized_menu_button" size 24 outlines [(3, "#2E1503EF", 0, 0)]',
        'text _("{0}: {1}").format(player, jn_blackjack._getHandSum(True)) style "categorized_menu_button" size 24 outlines [(3, "#2E1503EF", 0, 0)]'
    )
    txt = txt.replace(
        'text _(__("Turn: {0}").format(jn_blackjack._getCurrentTurnLabel())) style "blackjack_note_text"',
        'text (_("Turn: {0}").format(__(jn_blackjack._getCurrentTurnLabel()))) style "blackjack_note_text"'
    )
    txt = txt.replace(
        'text "Turn: {0}".format(jn_blackjack._getCurrentTurnLabel()) style "blackjack_note_text"',
        'text (_("Turn: {0}").format(__(jn_blackjack._getCurrentTurnLabel()))) style "blackjack_note_text"'
    )
    txt = txt.replace(
        'return __("Yours!") if _is_player_turn else "[n_name]"',
        'return __("Yours!") if _is_player_turn else store.n_name'
    )
    txt = txt.replace(
        'return "Yours!" if _is_player_turn else "[n_name]"',
        'return __("Yours!") if _is_player_turn else store.n_name'
    )
    txt = txt.replace(
        'return "[n_name]: ? + {0}".format(_getHandSum(is_player=False) - _natsuki_hand[0][1]) if len(_natsuki_hand) > 1 else "[n_name]: 0"',
        'return u"{0}: ? + {1}".format(store.n_name, _getHandSum(is_player=False) - _natsuki_hand[0][1]) if len(_natsuki_hand) > 1 else u"{0}: 0".format(store.n_name)'
    )
    txt = txt.replace(
        'return "[n_name]: {0}".format(_getHandSum(is_player=False))',
        'return u"{0}: {1}".format(store.n_name, _getHandSum(is_player=False))'
    )
    for raw in [
        'Do you actually {i}want{/i} to play blackjack or not?',
        'You can {i}easily{/i} play at least a couple more games...{w=0.5} right?',
        "You're sure you don't wanna keep playing,{w=0.2} [player]?",
        'You can at {i}least{/i} stick it out to the end of this one,{w=0.2} right?',
    ]:
        txt = txt.replace('$ natsuki_prompt = "%s"' % raw, '$ natsuki_prompt = __("%s")' % raw)
    return txt


def patch_script_snap(txt):
    txt = txt.replace(
        'return __("Yours!") if _is_player_turn else "[n_name]"',
        'return __("Yours!") if _is_player_turn else store.n_name'
    )
    txt = txt.replace(
        'return "Yours!" if _is_player_turn else "[n_name]"',
        'return __("Yours!") if _is_player_turn else store.n_name'
    )
    txt = txt.replace(
        'text _(__("Cards down: {0}").format(len(jn_snap._cards_on_table))) size 32 xpos 1000 ypos 50 style "categorized_menu_button"',
        'text (_("Cards down: {0}").format(len(jn_snap._cards_on_table))) size 32 xpos 1000 ypos 50 style "categorized_menu_button"'
    )
    txt = txt.replace(
        'text "Cards down: {0}".format(len(jn_snap._cards_on_table)) size 32 xpos 1000 ypos 50 style "categorized_menu_button"',
        'text (_("Cards down: {0}").format(len(jn_snap._cards_on_table))) size 32 xpos 1000 ypos 50 style "categorized_menu_button"'
    )
    txt = txt.replace(
        'text _(__("Your hand: {0}").format(len(jn_snap._player_hand))) size 22 xpos 750 ypos 125 style "categorized_menu_button"',
        'text (_("Your hand: {0}").format(len(jn_snap._player_hand))) size 22 xpos 750 ypos 125 style "categorized_menu_button"'
    )
    txt = txt.replace(
        'text "Your hand: {0}".format(len(jn_snap._player_hand)) size 22 xpos 750 ypos 125 style "categorized_menu_button"',
        'text (_("Your hand: {0}").format(len(jn_snap._player_hand))) size 22 xpos 750 ypos 125 style "categorized_menu_button"'
    )
    txt = txt.replace(
        'text _(__("[n_name]\'s hand: {0}").format(len(jn_snap._natsuki_hand))) size 22 xpos 750 ypos 195 style "categorized_menu_button"',
        'text (_("[n_name]\'s hand: {0}").format(len(jn_snap._natsuki_hand))) size 22 xpos 750 ypos 195 style "categorized_menu_button"'
    )
    txt = txt.replace(
        'text "[n_name]\'s hand: {0}".format(len(jn_snap._natsuki_hand)) size 22 xpos 750 ypos 195 style "categorized_menu_button"',
        'text (_("[n_name]\'s hand: {0}").format(len(jn_snap._natsuki_hand))) size 22 xpos 750 ypos 195 style "categorized_menu_button"'
    )
    txt = txt.replace(
        'text _(__("Turn: {0}").format(jn_snap._getCurrentTurnLabel())) size 22 xpos 750 ypos 265 style "categorized_menu_button"',
        'text (_("Turn: {0}").format(__(jn_snap._getCurrentTurnLabel()))) size 22 xpos 750 ypos 265 style "categorized_menu_button"'
    )
    txt = txt.replace(
        'text "Turn: {0}".format(jn_snap._getCurrentTurnLabel()) size 22 xpos 750 ypos 265 style "categorized_menu_button"',
        'text (_("Turn: {0}").format(__(jn_snap._getCurrentTurnLabel()))) size 22 xpos 750 ypos 265 style "categorized_menu_button"'
    )
    for raw in ("Let's play again!", "We're playing again!", "Again!"):
        txt = txt.replace('$ play_again_prompt = "%s"' % raw, '$ play_again_prompt = __("%s")' % raw)
    return txt


def patch_splash(txt):
    txt = txt.replace(
        '"Game files for Doki Doki Literature Club are required to play this mod and can be downloaded for free at: http://ddlc.moe"',
        '"Game files for Doki Doki Literature Club are required to play this mod and can be downloaded for free at: http://ddlc.moe"\n'
        '        if jn_is_ru():\n'
        '            "Портирование и русифицирование модификации было выполнено автором @Q_Qmod, телеграм-канал с портами @frostbyteport. Рекомендуем зайти!"\n'
        '        else:\n'
        '            "Porting and Russian localization of this mod were made by @Q_Qmod, Telegram channel with ports: @frostbyteport. Recommended to join!"'
    )
    txt = txt.replace(
        '$ renpy.display_menu(items=[ ("I agree.", True)], screen="choice_centred")',
        '$ renpy.display_menu(items=[ (__("I agree."), True)], screen="choice_centred")\n'
        '        if jn_is_ru():\n'
        '            "Портирован и русифицирован мод был автором @Q_Qmod, телеграм-канал @frostbyteport, рекомендуем зайти в данный Телеграм-канал: {a=https://t.me/frostbyteport}https://t.me/frostbyteport{/a}"\n'
        '        else:\n'
        '            "Ported and localized into Russian by @Q_Qmod, Telegram channel @frostbyteport, recommend joining this Telegram channel: {a=https://t.me/frostbyteport}https://t.me/frostbyteport{/a}"'
    )
    return txt


def patch_script_introduction(txt):
    txt = txt.replace(
        '$ renpy.display_menu(items=[ ("Restore natsuki.chr", True)], screen="choice_centred_mute")',
        '$ renpy.display_menu(items=[ (__("Restore natsuki.chr"), True)], screen="choice_centred_mute")'
    )
    return txt


def patch_custom_music(txt):
    txt = txt.replace('$ music_title = "Unknown track"', '$ music_title = __("Unknown track")')
    for raw in ("Strawberry daydream", "Stars that shimmer", "Just Natsuki", "Space classroom", "Vacation!"):
        txt = txt.replace('display_prompt="%s"' % raw, 'display_prompt=__("%s")' % raw)
    return txt


def patch_headpats(txt):
    for raw in [
        "...Satisfied?",
        "Happy now,{w=0.2} [player]?",
        "...Y-{w=0.3}you're done now?",
        "A-{w=0.2}all done,{w=0.2} [player]?",
        "I-{w=0.2}is that all,{w=0.2} [player]?",
        "...Good.",
        "...A-{w=0.2}about time.",
        "Finally...{w=0.5} jeez...",
        "T-{w=0.2}took you long enough.",
        "Finally...",
    ]:
        txt = txt.replace('"%s"' % raw, '__("%s")' % raw)
    return txt


def patch_compliments(txt):
    txt = txt.replace(
        '$ friend_type = "girlfriend" if Natsuki.isLove(higher=True) else "friend"',
        '$ friend_type = __("girlfriend") if Natsuki.isLove(higher=True) else __("friend")'
    )
    return txt


def patch_farewells(txt):
    txt = txt.replace(
        '$ feeling_like = "feeling sick" if jn_admissions.last_admission_type == jn_admissions.TYPE_SICK else "feeling tired"',
        '$ feeling_like = __("feeling sick") if jn_admissions.last_admission_type == jn_admissions.TYPE_SICK else __("feeling tired")'
    )
    return txt


def patch_events(txt):
    txt = txt.replace(
        '$ random_tease = random.choice(["dork", "dope"])',
        '$ random_tease = random.choice([__("dork"), __("dope")])'
    )
    txt = txt.replace(
        '$ time_of_day = "day" if jn_is_day() else "night"',
        '$ time_of_day = __("day") if jn_is_day() else __("night")'
    )
    txt = txt.replace(
        '$ time_of_day = "today" if jn_is_day() else "tonight"',
        '$ time_of_day = __("today") if jn_is_day() else __("tonight")'
    )
    return txt


def patch_greetings(txt):
    txt = txt.replace(
        '$ chosen_endearment = random.choice(["babe", "hun"])',
        '$ chosen_endearment = random.choice([__("babe"), __("hun")])'
    )
    return txt


def patch_data_migrations(txt):
    txt = txt.replace(
        "            global current_version_latest\n",
        ""
    )
    txt = txt.replace(
        "    def checkCurrentVersionIsLatest(notify_if_current=False):",
        "    def checkCurrentVersionIsLatest(notify_if_current=False):\n        global current_version_latest\n        if renpy.android:\n            current_version_latest = True\n            return True"
    )
    return txt


def patch_outfits(txt):
    txt = txt.replace(
        '$ chosen_tease = jn_utils.getRandomTease() if Natsuki.isEnamored(higher=True) else "dummy"',
        '$ chosen_tease = jn_utils.getRandomTease() if Natsuki.isEnamored(higher=True) else __("dummy")'
    )
    txt = txt.replace(
        'renpy.notify("Outfit deleted!")',
        'renpy.notify(__("Outfit deleted!"))'
    )
    txt = txt.replace(
        '$ outfit_name = _return.display_name.lower().capitalize()',
        '$ outfit_name = __(_return.display_name)'
    )
    txt = txt.replace('textbutton "Nevermind":', 'textbutton _("Nevermind"):')
    txt = txt.replace('textbutton display_prompt:', 'textbutton __(display_prompt):')
    txt = txt.replace('else "None"):', 'else _("None")):')
    return txt


def patch_nicknames(txt):
    # Support Russian loved/disliked/funny nicknames alongside English + re.UNICODE
    old_loved = '    NATSUKI_LOVED_NICKNAME_REGEX = re.compile(\'|\'.join({'
    ru_loved = '''    NATSUKI_LOVED_NICKNAME_REGEX = re.compile('|'.join({
        u"^ангел$", u"^малышка$", u"^красавица$", u"^конфетка$", u"^печенька$", u"^кексик$",
        u"^милашка$", u"^дорогая$", u"^куколка$", u"^сладкая$", u"^солнышко$", u"^принцесса$",
        u"^королева$", u"^кошечка$", u"^котенок$", u"^котёнок$", u"^любовь$", u"^цветочек$",
        u"^нат$", u"^нацу$", u"^натя$", u"^суки$",'''
    assert old_loved in txt
    txt = txt.replace(old_loved, ru_loved, 1)
    txt = txt.replace('}), re.IGNORECASE)', '}), re.IGNORECASE | re.UNICODE)')

    old_disliked = '    NATSUKI_DISLIKED_NICKNAME_REGEX = re.compile(\'|\'.join({'
    ru_disliked = '''    NATSUKI_DISLIKED_NICKNAME_REGEX = re.compile('|'.join({
        u"^(папа|папочка|отец)$", u"^моника$", u"^сайори$", u"^юри$",'''
    assert old_disliked in txt
    txt = txt.replace(old_disliked, ru_disliked, 1)
    return txt


def patch_topics(txt):
    txt = txt.replace(
        'if nickname.lower() == "nevermind":',
        'if nickname.lower() in ("nevermind", u"не важно", u"неважно", u"отмена"):'
    )
    txt = txt.replace(
        'elif nickname.lower() == "natsuki":',
        'elif nickname.lower() in ("natsuki", u"нацуки"):'
    )
    txt = txt.replace(
        'n_name = "Natsuki"',
        'n_name = u"Нацуки" if jn_is_ru() else "Natsuki"'
    )
    txt = txt.replace(
        'prompt="I love you, {0}!".format(n_name),',
        'prompt=__("I love you, [n_name]!"),'
    )
    txt = txt.replace(
        'prompt=__("I love you, {0}!").format(n_name),',
        'prompt=__("I love you, [n_name]!"),'
    )
    # Pet options and opening prompts
    for raw in [
        "Do you have any pets,{w=0.2} or...?",
        "Did you just get another pet,{w=0.2} or...?",
        "Yes, I do.", "Yes, I did.",
        "No, I don't.", "No, I didn't.",
        "I used to.", "I lost one.",
        "Birds", "Cats", "Chameleons", "Dogs", "Ferrets", "Fish",
        "Frogs", "Geckos", "Gerbils", "Guinea pigs", "Hamsters",
        "Horses", "Insects", "Lizards", "Mice", "Rats", "Rabbits",
        "Snakes", "Something else",
        "Drinking something else now?", "What's your pick?",
        "Anything new in the language department?", "You know any other languages?",
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ]:
        txt = txt.replace('"%s"' % raw, '__("%s")' % raw)

    # Sort pets by translated display string
    txt = txt.replace("$ pet_options.sort()", "$ pet_options.sort(key=lambda o: o[0])")

    # Input prompts
    txt = txt.replace(
        '$ player_input = renpy.input("Enter your API key (or type Nevermind to go back):")',
        '$ player_input = renpy.input(__("Enter your API key (or type Nevermind to go back):"))'
    )
    txt = txt.replace(
        '$ player_latitude = renpy.input(prompt="Enter your {b}latitude{/b}:", allow="0123456789.")',
        '$ player_latitude = renpy.input(prompt=__("Enter your {b}latitude{/b}:"), allow="0123456789.")'
    )
    txt = txt.replace(
        '$ player_longitude = renpy.input("Enter your {b}longitude{/b}:", allow="0123456789.")',
        '$ player_longitude = renpy.input(__("Enter your {b}longitude{/b}:"), allow="0123456789.")'
    )
    txt = txt.replace(
        '$ player_input = int(renpy.input(prompt="How tall are you in {i}centimeters{/i},{w=0.2} [player]?", allow="0123456789"))',
        '$ player_input = int(renpy.input(prompt=__("How tall are you in {i}centimeters{/i},{w=0.2} [player]?"), allow="0123456789"))'
    )
    txt = txt.replace(
        'prompt="What did you have in mind,{w=0.2} [player]?"',
        'prompt=__("What did you have in mind,{w=0.2} [player]?")'
    )
    txt = txt.replace(
        'prompt="What were you thinking of,{w=0.3} [player]?"',
        'prompt=__("What were you thinking of,{w=0.3} [player]?")'
    )
    txt = txt.replace(
        'prompt="What day were you born on?"',
        'prompt=__("What day were you born on?")'
    )

    # Translate activities & tea/coffee & response month & birthday formatted & eye/hair descriptors cleanly
    txt = txt.replace('$ activity_options.append("drawing")', '$ activity_options.append(__("drawing"))')
    txt = txt.replace('$ activity_options.append("coding")', '$ activity_options.append(__("coding"))')
    txt = txt.replace('$ activity_options.append("working")', '$ activity_options.append(__("working"))')

    txt = txt.replace(
        '$ response_month = datetime.date(datetime.date.today().year, player_birthday_month, 1).strftime("%B")',
        '$ response_month = __(datetime.date(datetime.date.today().year, player_birthday_month, 1).strftime("%B"))'
    )
    txt = txt.replace(
        '''    $ birthday_formatted = "{0} {1}{2}".format(
        jnGetMonthNameFromInt(persistent._jn_player_birthday_day_month[1]),
        persistent._jn_player_birthday_day_month[0],
        jn_utils.getNumberOrdinal(persistent._jn_player_birthday_day_month[0])
    )''',
        '''    $ birthday_formatted = jn_format_birthday(
        persistent._jn_player_birthday_day_month[0],
        persistent._jn_player_birthday_day_month[1],
        jnGetMonthNameFromInt(persistent._jn_player_birthday_day_month[1]),
        jn_utils.getNumberOrdinal(persistent._jn_player_birthday_day_month[0])
    )'''
    )
    txt = txt.replace(
        'if persistent.jn_player_appearance_eye_colour == "Other":\n                eye_colour_descriptor = "calm"\n\n            else:\n                eye_colour_descriptor = persistent.jn_player_appearance_eye_colour.lower()\n\n            # Get the descriptor for the hair colour\n            if persistent.jn_player_appearance_hair_colour == "Other":\n                hair_colour_descriptor = "shiny"\n\n            else:\n                hair_colour_descriptor = persistent.jn_player_appearance_hair_colour.lower()',
        'if persistent.jn_player_appearance_eye_colour == "Other":\n                eye_colour_descriptor = __("calm")\n\n            else:\n                eye_colour_descriptor = jn_tr_eye_colour(persistent.jn_player_appearance_eye_colour)\n\n            # Get the descriptor for the hair colour\n            if persistent.jn_player_appearance_hair_colour == "Other":\n                hair_colour_descriptor = __("shiny")\n\n            else:\n                hair_colour_descriptor = jn_tr_hair_colour(persistent.jn_player_appearance_hair_colour)'
    )
    txt = txt.replace(
        '$ hair_length_descriptor = persistent.jn_player_appearance_hair_length.lower()',
        '$ hair_length_descriptor = jn_tr_hair_length(persistent.jn_player_appearance_hair_length)'
    )
    txt = txt.replace(
        'if persistent.jn_player_tea_coffee_preference in ["tea", "coffee"]:\n        n 1fsqss "Downing some [persistent.jn_player_tea_coffee_preference],{w=1}{nw}"',
        'if persistent.jn_player_tea_coffee_preference in ["tea", "coffee"]:\n        $ _jn_drink_ru = jn_tr_drink(persistent.jn_player_tea_coffee_preference)\n        n 1fsqss "Downing some [_jn_drink_ru],{w=1}{nw}"'
    )
    txt = txt.replace(
        'n 3cslss "Even if you {i}did{/i} say you had [persistent._jn_player_pet] already."',
        '$ _jn_pet_ru = jn_tr_pet(persistent._jn_player_pet)\n                n 3cslss "Even if you {i}did{/i} say you had [_jn_pet_ru] already."'
    )

    # Wrap all 14 lines of player_is_wrong_responses
    for raw in [
        "Nope!{w=0.2} I love {i}you{/i} more!",
        "Sorry,{w=0.1} bub!{w=0.2} I definitely love {i}you{/i} more!",
        "Ehehe.{w=0.2} Nope~!{w=0.2} We both know I love {i}you{/i} more.",
        "Hmm...{w=0.3} nah.{w=0.2} Pretty sure I love {i}you{/i} more!",
        "Nooooope~!{w=0.2} I love {i}you{/i} more!",
        "Silly [player]~.{w=0.2} I love {i}you{/i} more,{w=0.1} remember?",
        "Mmmmmmmm...{w=0.3} nope!{w=0.2} I love {i}you{/i} way more,{w=0.1} [player]~!",
        "Come come now,{w=0.1} [player].{w=0.2}  Don't be silly!{w=0.2} I definitely love {i}you{/i} more.",
        "Wait...{w=0.3} can you hear that?{w=0.2} Oh!{w=0.2} It's how wrong you are -{w=0.1} I love you more,{w=0.1} dummy!",
        "You're only wasting your time,{w=0.1} [player]~.{w=0.2} I love {i}you{/i} waaay more!",
        "My,{w=0.1} oh my,{w=0.1} [player].{w=0.2} Don't you know that I love {i}you{/i} more by now?{w=0.2} Ehehe.",
        "Uh huh...{w=0.3} Nat hears you,{w=0.1} Nat knows you're wrong.{w=0.1} I love {i}you{/i} more,{w=0.1} you goof!",
        "You're adorable when you're in denial,{w=0.1} [player].{w=0.2} Ehehe.{w=0.2} I love {i}you{/i} more~!",
        "Aww,{w=0.1} come on now,{w=0.1} [player].{w=0.2} If you {i}really{/i} loved me,{w=0.2} you'd admit I love {i}you{/i} more!",
    ]:
        txt = txt.replace('"%s"' % raw, '__("%s")' % raw)

    # Poem options / joke options Nevermind
    txt = txt.replace('call screen scrollable_choice_menu(poem_options, ("Nevermind.", None))', 'call screen scrollable_choice_menu(poem_options, (__("Nevermind."), None))')
    txt = txt.replace('        ("Nevermind.", None),', '        (__("Nevermind."), None),')
    txt = txt.replace('poem_options.sort(key = lambda option: option[0])', 'poem_options.sort(key = lambda option: __(option[0]))')
    txt = txt.replace('joke_options.sort(key = lambda option: option[0])', 'joke_options.sort(key = lambda option: __(option[0]))')
    return txt


def write_localization_hook():
    aa_dir = os.path.join(STAGED_GAME, "aa_early")
    os.makedirs(aa_dir, exist_ok=True)
    content = '''# Russian font mapping & localization helpers for Just Natsuki (v1.3.5) [RU]

init -998 python:
    config.default_language = "russian"
    if persistent.language is None or persistent.language == "":
        persistent.language = "russian"
    if persistent.language == "russian":
        renpy.game.preferences.language = "russian"
    elif persistent.language == "english":
        renpy.game.preferences.language = None

init -900 python:
    JN_RU_FONT_MAP = {
        "mod_assets/fonts/natsuki.ttf": "tl/russian/fonts/Rotonda.ttf",
        "gui/font/RifficFree-Bold.ttf": "tl/russian/fonts/v_CCBellyLaugh.ttf",
        "gui/font/Halogen.ttf": "tl/russian/fonts/PTM55F.ttf",
        "gui/font/VerilySerifMono.otf": "tl/russian/fonts/consola.ttf",
        "gui/font/Aller_Rg.ttf": "tl/russian/fonts/Rotonda.ttf",
        "gui/font/Vera.ttf": "tl/russian/fonts/Rotonda.ttf",
        "gui/font/s1.ttf": "tl/russian/fonts/Rotonda.ttf",
    }

    def jn_is_ru():
        return (getattr(persistent, "language", None) == "russian") or (renpy.game.preferences.language == "russian")

    def jn_ru_pick(ru_val, en_val):
        return ru_val if jn_is_ru() else en_val

    def jn_tr(text):
        try:
            return renpy.translate_string(text)
        except Exception:
            return text

    def jn_tr_eye_colour(val):
        if jn_is_ru():
            m = {
                "Amber": u"янтарные",
                "Blue": u"голубые",
                "Brown": u"карие",
                "Grey": u"серые",
                "Green": u"зелёные",
                "Hazel": u"ореховые",
                "Mixed": u"разноцветные",
            }
            return m.get(val, u"спокойные")
        return (val or "calm").lower()

    def jn_tr_hair_colour(val):
        if jn_is_ru():
            m = {
                "Auburn": u"каштаново-рыжие",
                "Black": u"чёрные",
                "Blond": u"светлые",
                "Brown": u"каштановые",
                "Grey": u"пепельные",
                "Red": u"рыжие",
                "White": u"белые",
            }
            return m.get(val, u"блестящие")
        return (val or "shiny").lower()

    def jn_tr_hair_length(val):
        if jn_is_ru():
            m = {
                "Short": u"короткие",
                "Mid-length": u"средней длины",
                "Long": u"длинные",
            }
            return m.get(val, u"")
        return (val or "").lower()

    def jn_tr_drink(val):
        if jn_is_ru():
            return {
                "tea": u"чая",
                "coffee": u"кофе",
            }.get(val, val or u"чая")
        return val or ""

    def jn_tr_pet(val):
        if jn_is_ru():
            return {
                "birds": u"птицы",
                "cats": u"кошки",
                "chameleons": u"хамелеоны",
                "dogs": u"собаки",
                "ferrets": u"хорьки",
                "fish": u"рыбки",
                "frogs": u"лягушки",
                "geckos": u"гекконы",
                "gerbils": u"песчанки",
                "guinea_pigs": u"морские свинки",
                "hamsters": u"хомячки",
                "horses": u"лошади",
                "insects": u"насекомые",
                "lizards": u"ящерицы",
                "mice": u"мышки",
                "rats": u"крыски",
                "rabbits": u"кролики",
                "snakes": u"змеи",
                "something_else": u"питомцы",
            }.get(val, val or u"питомцы")
        return val or ""

    def jn_format_birthday(day, month_int, en_month_name, en_ordinal):
        if jn_is_ru():
            months_gen = {
                1: u"января", 2: u"февраля", 3: u"марта", 4: u"апреля",
                5: u"мая", 6: u"июня", 7: u"июля", 8: u"августа",
                9: u"сентября", 10: u"октября", 11: u"ноября", 12: u"декабря",
            }
            return u"{0} {1}".format(day, months_gen.get(month_int, unicode(month_int)))
        return "{0} {1}{2}".format(en_month_name, day, en_ordinal)

    def jn_sync_n_name():
        try:
            cur = getattr(persistent, "_jn_nicknames_natsuki_current_nickname", "Natsuki")
            if cur in (None, "", "Natsuki", u"Нацуки"):
                store.n_name = u"Нацуки" if jn_is_ru() else "Natsuki"
        except Exception:
            pass

    def jn_apply_ru_fonts():
        is_ru = jn_is_ru()
        if is_ru:
            for src_font, dst_font in JN_RU_FONT_MAP.items():
                config.font_replacement_map[(src_font, False, False)] = (dst_font, False, False)
                config.font_replacement_map[(src_font, True, False)] = (dst_font, True, False)
                config.font_replacement_map[(src_font, False, True)] = (dst_font, False, True)
                config.font_replacement_map[(src_font, True, True)] = (dst_font, True, True)
        else:
            for src_font in JN_RU_FONT_MAP.keys():
                for b in (False, True):
                    for i in (False, True):
                        config.font_replacement_map.pop((src_font, b, i), None)

        jn_sync_n_name()
        try:
            layout.QUIT = jn_tr("Are you sure you want to quit?")
            layout.MAIN_MENU = jn_tr("Are you sure you want to return to the main menu?\\nThis will lose unsaved progress.")
            layout.ARE_YOU_SURE = jn_tr("Are you sure?")
            layout.DELETE_SAVE = jn_tr("Are you sure you want to delete this save?")
            layout.OVERWRITE_SAVE = jn_tr("Are you sure you want to overwrite your save?")
            layout.LOADING = jn_tr("Loading will lose unsaved progress.\\nAre you sure you want to do this?")
        except Exception:
            pass

    def jn_switch_language(lang):
        if lang == "russian":
            persistent.language = "russian"
            renpy.change_language("russian")
        elif lang is None or lang == "english":
            persistent.language = "english"
            renpy.change_language(None)
        else:
            persistent.language = lang
            renpy.change_language(lang)
        if renpy.android:
            try:
                from jnius import autoclass
                JnBridge = autoclass("org.renpy.android.JnBridge".encode("utf-8"))
                JnBridge.setPreferredLanguage("ru" if lang == "russian" else "en")
            except Exception:
                pass
        jn_apply_ru_fonts()
        renpy.save_persistent()
        renpy.restart_interaction()

init 1200 python:
    jn_apply_ru_fonts()
'''
    open(os.path.join(aa_dir, "00_localization_jn_ru.rpy"), "w", encoding="utf-8", newline="\n").write(content)


def write_android_overlay():
    content = '''default persistent.jn_show_affinity_hud = True

init python:
    import os

    if renpy.android:
        from jnius import autoclass
        JnBridge = autoclass("org.renpy.android.JnBridge".encode("utf-8"))
        PythonSDLActivity = autoclass("org.renpy.android.PythonSDLActivity".encode("utf-8"))

        def jn_toggle_sys_keyboard():
            try:
                JnBridge.toggleSystemKeyboard()
            except Exception:
                pass

        def jn_toggle_vkb():
            try:
                JnBridge.toggleVirtualKeyboard()
            except Exception:
                pass

        def jn_is_ext_backup_enabled():
            try:
                return bool(JnBridge.isExtBackupEnabledForGame())
            except Exception:
                return True

        def jn_toggle_ext_backup():
            try:
                enabled = bool(JnBridge.toggleExtBackupForGame())
                _msg = u"Авто-бэкап включён (Documents/JustNatsuki_RU)" if enabled else u"Авто-бэкап отключён"
                JnBridge.showToastMessage(_msg.encode("utf-8"))
            except Exception:
                pass

        def jn_backup_now():
            try:
                JnBridge.syncSavesToExternalAsync(PythonSDLActivity.mActivity)
                JnBridge.showToastMessage(u"Бэкап сохраняется в Documents/JustNatsuki_RU".encode("utf-8"))
            except Exception:
                pass

        def jn_toast(msg):
            try:
                if isinstance(msg, unicode):
                    msg = msg.encode("utf-8")
                JnBridge.showToastMessage(msg)
            except Exception:
                pass
    else:
        def jn_toggle_sys_keyboard():
            pass

        def jn_toggle_vkb():
            pass

        def jn_is_ext_backup_enabled():
            return False

        def jn_toggle_ext_backup():
            pass

        def jn_backup_now():
            pass

        def jn_toast(msg):
            pass

    JN_GIFTS_MENU = [
        (
            u"Принадлежности для вечеринки",
            "party_supplies.nats",
            u"Для Дня рождения Нацуки (1 мая) — кладёт party_supplies.nats в characters/"
        ),
    ]

    jn_last_gift_status = u""
    jn_port_tab = "gifts"

    def jn_gift_exists(filename):
        try:
            return os.path.exists(os.path.join(config.basedir, "characters", filename))
        except Exception:
            return False

    def jn_give_gift(filename, title_ru):
        global jn_last_gift_status
        try:
            chars_dir = os.path.join(config.basedir, "characters")
            if not os.path.isdir(chars_dir):
                os.makedirs(chars_dir)
            fpath = os.path.join(chars_dir, filename)
            with open(fpath, "wb") as f:
                f.write(b"gift")
            jn_last_gift_status = u"Подарок «%s» (%s) создан в characters/!" % (title_ru, filename)
            jn_toast(u"Подарок «%s» добавлен в characters/" % title_ru)
        except Exception as e:
            jn_last_gift_status = u"Ошибка: %s" % unicode(e)

    def jn_remove_gift(filename, title_ru):
        global jn_last_gift_status
        try:
            fpath = os.path.join(config.basedir, "characters", filename)
            if os.path.exists(fpath):
                os.remove(fpath)
                jn_last_gift_status = u"Файл %s удалён из characters/." % filename
            else:
                jn_last_gift_status = u"Файл %s не найден." % filename
        except Exception as e:
            jn_last_gift_status = u"Ошибка: %s" % unicode(e)

    def jn_get_hud_stats():
        try:
            pts = float(persistent.affinity or 0.0)
        except Exception:
            pts = 0.0
        try:
            st = Natsuki._getAffinityState()
        except Exception:
            st = jn_affinity.NORMAL

        # 9 states from jn_affinity (RUINED=1 .. LOVE=9)
        tier_map = {
            jn_affinity.RUINED: (1, u"Разрушена", "#7F1D1D"),
            jn_affinity.BROKEN: (2, u"Сломлена", "#991B1B"),
            jn_affinity.DISTRESSED: (3, u"Огорчена", "#DC2626"),
            jn_affinity.UPSET: (4, u"Расстроена", "#EA580C"),
            jn_affinity.NORMAL: (5, u"Нормально", "#D97706"),
            jn_affinity.HAPPY: (6, u"Довольна", "#EAB308"),
            jn_affinity.AFFECTIONATE: (7, u"Привязана", "#EC4899"),
            jn_affinity.ENAMORED: (8, u"Влюблена", "#F472B6"),
            jn_affinity.LOVE: (9, u"Любовь", "#FF5FA2"),
        }
        lvl, label_ru, bar_color = tier_map.get(st, (5, u"Нормально", "#D97706"))
        is_love = (lvl >= 7)
        try:
            days = int(jn_utils.get_total_gameplay_days())
        except Exception:
            days = 0
        try:
            visits = int(persistent.jn_total_visit_count or 0)
        except Exception:
            visits = 0
        return lvl, label_ru, bar_color, pts, is_love, days, visits

screen jn_android_kb_btn():
    if renpy.android:
        zorder 120
        button:
            xpos 1100
            ypos 14
            xysize (110, 36)
            background "#2A1220CC"
            hover_background "#52203DEE"
            action Show("jn_port_menu")
            text "⚙ Порт" size 17 color "#FFFFFF" align (0.5, 0.5) font "DejaVuSans.ttf"
        button:
            xpos 1218
            ypos 14
            xysize (48, 36)
            background "#2A1220CC"
            hover_background "#52203DEE"
            action Function(jn_toggle_sys_keyboard)
            text "⌨" size 20 color "#FFFFFF" align (0.5, 0.5) font "DejaVuSans.ttf"

screen jn_affinity_hud():
    if (
        persistent.jn_show_affinity_hud
        and not main_menu
        and jn_introduction.JNIntroductionStates(persistent.jn_introduction_state) == jn_introduction.JNIntroductionStates.complete
        and not Natsuki.isInGame()
        and not renpy.get_screen("poem_view")
        and not renpy.get_screen("preferences")
        and not renpy.get_screen("history")
        and not renpy.get_screen("hotkeys")
    ):
        zorder 110
        $ _lvl, _lbl, _clr, _pts, _love, _days, _visits = jn_get_hud_stats()
        frame:
            xpos 1266
            ypos 706
            xanchor 1.0
            yanchor 1.0
            padding (10, 7)
            background "#1D0E17CC"
            vbox:
                spacing 4
                hbox:
                    spacing 7
                    text ("♥" if _love else "♡") size 16 color ("#FF6FA9" if _love else "#E5B8CC") font "DejaVuSans.ttf" yalign 0.5
                    text (u"%s %d/9" % (_lbl, _lvl)) size 14 color "#FFF0F6" font "DejaVuSans.ttf" yalign 0.5
                    text ("(%.0f)" % _pts) size 13 color "#F9A8D4" font "DejaVuSans.ttf" yalign 0.5
                fixed:
                    xysize (190, 8)
                    add "#3F1A2E"
                    frame:
                        xysize (max(6, int(190 * _lvl / 9)), 8)
                        background _clr

screen jn_port_menu():
    modal True
    zorder 220

    add Solid("#000000AA")

    frame:
        align (0.5, 0.5)
        xsize 920
        ysize 600
        padding (24, 20)
        background "#20101AF2"

        vbox:
            spacing 14

            hbox:
                xfill True
                text "Меню порта — Just Natsuki [[RU]" size 26 color "#FFF0F6" font "DejaVuSans.ttf" yalign 0.5
                textbutton "✕ Закрыть":
                    align (1.0, 0.5)
                    background "#4D1D37"
                    hover_background "#752A54"
                    padding (14, 6)
                    text_font "DejaVuSans.ttf"
                    text_size 18
                    text_color "#FFFFFF"
                    action Hide("jn_port_menu")

            hbox:
                spacing 12
                textbutton "★ Подарки (.nats)":
                    background ("#BE185D" if jn_port_tab == "gifts" else "#38182A")
                    hover_background "#DB2777"
                    padding (16, 8)
                    text_font "DejaVuSans.ttf"
                    text_size 18
                    text_color "#FFFFFF"
                    action SetVariable("jn_port_tab", "gifts")
                textbutton "⚙ Настройки и статус":
                    background ("#BE185D" if jn_port_tab == "settings" else "#38182A")
                    hover_background "#DB2777"
                    padding (16, 8)
                    text_font "DejaVuSans.ttf"
                    text_size 18
                    text_color "#FFFFFF"
                    action SetVariable("jn_port_tab", "settings")

            if jn_port_tab == "gifts":
                text "Нажми на подарок — файл создастся в папке characters/ (как на ПК):" size 16 color "#F9A8D4" font "DejaVuSans.ttf"
                if jn_last_gift_status:
                    text jn_last_gift_status size 16 color "#86EFAC" font "DejaVuSans.ttf"

                vbox:
                    spacing 10
                    for _g_title, _g_file, _g_desc in JN_GIFTS_MENU:
                        $ _exists = jn_gift_exists(_g_file)
                        frame:
                            xfill True
                            padding (14, 12)
                            background "#2F1523"
                            hbox:
                                xfill True
                                vbox:
                                    spacing 4
                                    text (_g_title + (u"  (в characters/ ✓)" if _exists else "")) size 18 color "#FFF0F6" font "DejaVuSans.ttf"
                                    text _g_desc size 14 color "#FBCFE8" font "DejaVuSans.ttf"
                                hbox:
                                    spacing 8
                                    align (1.0, 0.5)
                                    textbutton "Создать":
                                        background "#BE185D"
                                        hover_background "#DB2777"
                                        padding (14, 8)
                                        text_font "DejaVuSans.ttf"
                                        text_size 16
                                        text_color "#FFFFFF"
                                        action Function(jn_give_gift, _g_file, _g_title)
                                    if _exists:
                                        textbutton "Удалить":
                                            background "#4D1D37"
                                            hover_background "#752A54"
                                            padding (12, 8)
                                            text_font "DejaVuSans.ttf"
                                            text_size 16
                                            text_color "#FFFFFF"
                                            action Function(jn_remove_gift, _g_file, _g_title)

                    frame:
                        xfill True
                        padding (14, 12)
                        background "#28121E"
                        vbox:
                            spacing 6
                            text "О нарядах и подарках в Just Natsuki v1.3.5:" size 17 color "#FDE68A" font "DejaVuSans.ttf"
                            text "• В текущей ветке v1.3.5 из файлов в characters/ используется party_supplies.nats (для Дня рождения Нацуки 1 мая и при привязанности 100+)." size 14 color "#F3E8FF" font "DejaVuSans.ttf"
                            text "• Официальный Outfit Pack v1.3.1 (8 наборов костюмов от RaionArt) уже встроен в игру (custom_outfits/) и откроется автоматически вместе с меню нарядов." size 14 color "#F3E8FF" font "DejaVuSans.ttf"

            else:
                $ _lvl, _lbl, _clr, _pts, _love, _days, _visits = jn_get_hud_stats()
                vbox:
                    spacing 12
                    frame:
                        xfill True
                        padding (14, 12)
                        background "#2F1523"
                        vbox:
                            spacing 6
                            text (u"Отношения с %s: %s (%d/9, %.1f очков)" % (n_name, _lbl, _lvl, _pts)) size 17 color "#FFF0F6" font "DejaVuSans.ttf"
                            text (u"Визитов: %d | Дней вместе: %d | Наборов нарядов: %d" % (_visits, _days, len(jn_outfits.getAllOutfits()) if hasattr(store, "jn_outfits") else 0)) size 15 color "#F9A8D4" font "DejaVuSans.ttf"

                    hbox:
                        spacing 12
                        textbutton ("Шкала отношений в углу: " + ("ВКЛ" if persistent.jn_show_affinity_hud else "ВЫКЛ")):
                            xsize 410
                            ysize 48
                            background "#38182A"
                            hover_background "#9D174D"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action ToggleField(persistent, "jn_show_affinity_hud")

                        textbutton ("Авто-бэкап в Documents: " + ("ВКЛ" if jn_is_ext_backup_enabled() else "ВЫКЛ")):
                            xsize 410
                            ysize 48
                            background "#38182A"
                            hover_background "#9D174D"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action Function(jn_toggle_ext_backup)

                    hbox:
                        spacing 12
                        textbutton "Сделать бэкап сейчас":
                            xsize 410
                            ysize 48
                            background "#38182A"
                            hover_background "#9D174D"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action Function(jn_backup_now)

                        textbutton "Системная клавиатура (RU / EN)":
                            xsize 410
                            ysize 48
                            background "#38182A"
                            hover_background "#9D174D"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action Function(jn_toggle_sys_keyboard)

                    hbox:
                        spacing 12
                        textbutton "Язык: Русский":
                            xsize 410
                            ysize 48
                            background ("#BE185D" if jn_is_ru() else "#38182A")
                            hover_background "#DB2777"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action Function(jn_switch_language, "russian")

                        textbutton "Language: English":
                            xsize 410
                            ysize 48
                            background ("#BE185D" if not jn_is_ru() else "#38182A")
                            hover_background "#DB2777"
                            text_font "DejaVuSans.ttf"
                            text_size 17
                            text_color "#FFFFFF"
                            action Function(jn_switch_language, "english")

                    frame:
                        xfill True
                        padding (14, 10)
                        background "#28121E"
                        hbox:
                            xfill True
                            spacing 10
                            vbox:
                                spacing 3
                                yalign 0.5
                                text "Кредиты: владелец и автор порта — @Q_Qmod" size 15 color "#FFF0F6" font "DejaVuSans.ttf"
                                text "Телеграм-канал с портами: @frostbyteport (t.me/frostbyteport)" size 14 color "#F9A8D4" font "DejaVuSans.ttf"
                            hbox:
                                spacing 8
                                align (1.0, 0.5)
                                textbutton "@frostbyteport":
                                    background "#BE185D"
                                    hover_background "#DB2777"
                                    padding (12, 8)
                                    text_font "DejaVuSans.ttf"
                                    text_size 15
                                    text_color "#FFFFFF"
                                    action OpenURL("https://t.me/frostbyteport")
                                textbutton "@Q_Qmod":
                                    background "#4D1D37"
                                    hover_background "#752A54"
                                    padding (12, 8)
                                    text_font "DejaVuSans.ttf"
                                    text_size 15
                                    text_color "#FFFFFF"
                                    action OpenURL("https://t.me/Q_Qmod")

init 999 python:
    import time as _jn_time
    _jn_last_persist_sync = [0.0]

    def _jn_periodic_persist_cb():
        now = _jn_time.time()
        if (now - _jn_last_persist_sync[0]) >= 5.0:
            _jn_last_persist_sync[0] = now
            try:
                renpy.persistent.update(False)
            except Exception:
                pass

    if _jn_periodic_persist_cb not in config.periodic_callbacks:
        config.periodic_callbacks.append(_jn_periodic_persist_cb)
    if renpy.android and "jn_android_kb_btn" not in config.overlay_screens:
        config.overlay_screens.append("jn_android_kb_btn")
    if "jn_affinity_hud" not in config.overlay_screens:
        config.overlay_screens.append("jn_affinity_hud")
'''
    open(os.path.join(STAGED_GAME, "4-android.rpy"), "w", encoding="utf-8", newline="\n").write(content)


def write_extra_tl_keys():
    import json
    strings = ["None", "Temporary outfit", "Ahoge unlock", "Raincoat unlock", "Calm", "calm", "Shiny", "shiny"]
    for folder in ("custom_outfits", "custom_wearables"):
        d = os.path.join(STAGED, folder)
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".json"):
                obj = json.load(open(os.path.join(d, fn), encoding="utf-8"))
                dn = obj.get("display_name")
                if dn and dn not in strings:
                    strings.append(dn)

    # Extract exact poem bodies from script-poems.rpy AST via compile/exec in dummy scope
    poems_txt = open(os.path.join(STAGED_GAME, "script-poems.rpy"), encoding="utf-8").read()
    for m in re.finditer(r'poem=\(\n((?:\s+"(?:\\.|[^"\\])*"\n)+)\s+\)', poems_txt):
        body = "".join(eval(line.strip()) for line in m.group(1).strip().splitlines())
        if body and body not in strings:
            strings.append(body)

    lines = [
        "# Extra string keys for Ren'Py translation extractor (poems + jno-1.3.1 outfit packs)",
        "init 999 python:",
        "    if False:",
    ]
    for s in strings:
        esc = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        lines.append('        __("%s")' % esc)
    open(os.path.join(STAGED_GAME, "aa_early", "zz_extra_tl_keys.rpy"), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")


def main():
    if os.path.exists(STAGED):
        shutil.rmtree(STAGED)
    os.makedirs(STAGED_GAME, exist_ok=True)
    os.makedirs(os.path.join(STAGED, "characters"), exist_ok=True)
    os.makedirs(os.path.join(STAGED, "custom_music"), exist_ok=True)
    os.makedirs(os.path.join(STAGED, "custom_outfits"), exist_ok=True)
    os.makedirs(os.path.join(STAGED, "custom_wearables"), exist_ok=True)

    # 1. Copy base mod_assets and python-packages from upstream jn-1.3.5
    shutil.copytree(os.path.join(UPS_GAME, "mod_assets"), os.path.join(STAGED_GAME, "mod_assets"))
    shutil.copytree(os.path.join(UPS_GAME, "python-packages"), os.path.join(STAGED_GAME, "python-packages"))
    for root, dirs, files in os.walk(os.path.join(STAGED_GAME, "python-packages")):
        for fn in files:
            if fn.endswith((".dll", ".pyd", ".exe")):
                os.remove(os.path.join(root, fn))
    strip_utf8_coding_headers(os.path.join(STAGED_GAME, "python-packages"))

    # 2. Merge official Outfit Pack v1.3.1 (jno-1.3.1)
    for pack in sorted(os.listdir(OUTFITS_SRC)):
        pdir = os.path.join(OUTFITS_SRC, pack)
        if not os.path.isdir(pdir):
            continue
        for sub, dst_sub in [
            ("custom_outfits", os.path.join(STAGED, "custom_outfits")),
            ("custom_wearables", os.path.join(STAGED, "custom_wearables")),
            ("game/mod_assets", os.path.join(STAGED_GAME, "mod_assets")),
        ]:
            src_s = os.path.join(pdir, sub)
            if os.path.isdir(src_s):
                shutil.copytree(src_s, dst_sub, dirs_exist_ok=True)

    # 3. Copy fonts
    fonts_dir = os.path.join(STAGED_GAME, "tl/russian/fonts")
    os.makedirs(fonts_dir, exist_ok=True)
    for f in ("Rotonda.ttf", "v_CCBellyLaugh.ttf", "PTM55F.ttf", "consola.ttf"):
        shutil.copy2(os.path.join(RG_FONTS, f), os.path.join(fonts_dir, f))
    for f in ("ru_sans.ttf", "ru_display.ttf"):
        src = os.path.join(MAS_FONTS, f)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(fonts_dir, f))

    # 4. Copy all .rpy files from unofficial_repo (v1.3.5 + __() wrappers)
    for fn in sorted(os.listdir(UNO_GAME)):
        if fn.endswith(".rpy"):
            shutil.copy2(os.path.join(UNO_GAME, fn), os.path.join(STAGED_GAME, fn))

    # 5. Apply our clean Android & Russian patches
    patch_file("definitions.rpy", patch_definitions)
    patch_file("activity.rpy", patch_activity)
    patch_file("preferences.rpy", patch_preferences)
    patch_file("input_additions.rpy", patch_input_additions)
    patch_file("screens.rpy", patch_screens)
    patch_file("script-ch30.rpy", patch_script_ch30)
    patch_file("script-poems.rpy", patch_script_poems)
    patch_file("script-blackjack.rpy", patch_script_blackjack)
    patch_file("script-snap.rpy", patch_script_snap)
    patch_file("splash.rpy", patch_splash)
    patch_file("script-introduction.rpy", patch_script_introduction)
    patch_file("custom-music.rpy", patch_custom_music)
    patch_file("script-headpats.rpy", patch_headpats)
    patch_file("script-compliments.rpy", patch_compliments)
    patch_file("script-farewells.rpy", patch_farewells)
    patch_file("script-events.rpy", patch_events)
    patch_file("script-greetings.rpy", patch_greetings)
    patch_file("zz_data-migrations.rpy", patch_data_migrations)
    patch_file("outfits.rpy", patch_outfits)
    patch_file("script-nicknames.rpy", patch_nicknames)
    patch_file("script-topics.rpy", patch_topics)

    write_localization_hook()
    write_extra_tl_keys()
    write_android_overlay()

    print("staged_jn assembled successfully!")
    print("custom_outfits:", len(os.listdir(os.path.join(STAGED, "custom_outfits"))))
    print("custom_wearables:", len(os.listdir(os.path.join(STAGED, "custom_wearables"))))


if __name__ == "__main__":
    main()
