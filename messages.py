"""Every SMS Khabar sends. Roman Urdu, GSM-7 characters only, 160 characters or less."""
import re

GSM_OK = re.compile(r"^[A-Za-z0-9 .,:;!?()\-/+=_@#%&*\n]*$")
LEVEL_WORD = {"F1": "NIGRANI", "F2": "WARNING", "F3": "KHATRA"}
TAIL = "Reply 1 (theek) ya 2 (madad)."


def short(name, n=14):
    return str(name)[:n]


def alert(level, source, cluster, minutes, at_source):
    head = "KHABAR %s (%s): " % (LEVEL_WORD[level], level)
    if level == "F1":
        body = "%s mein paani barh raha hai. Nazar rakhein." % source
    elif level == "F2":
        if at_source:
            body = "%s mein paani barh raha hai. Tayyar rahein." % source
        else:
            body = "%s mein paani barh raha hai. %s tak lagbhag %d min. Tayyar rahein." % (source, cluster, minutes)
    else:
        if at_source:
            body = "%s mein sailaab aa chuka hai. Foran oonchi jagah jayein." % source
        else:
            body = "%s mein sailaab. %s tak lagbhag %d min. Foran oonchi jagah jayein." % (source, cluster, minutes)
    return "%s%s %s" % (head, body, TAIL)


def retry():
    return "KHABAR YAAD-DIHANI: Jawab nahi mila. Aap theek hain? " + TAIL


def check_neighbour(name, phone):
    return "KHABAR: %s (%s) ne jawab nahi diya. Dekh lein. Theek hon to reply OK %s." % (
        short(name), phone, short(name))


def help_request(name, cluster, people, phone):
    return "KHABAR MADAD: %s (%s) ko madad chahiye, %d log. Phone %s. Pahunch kar reply OK %s." % (
        short(name), cluster, people, phone, short(name))


def ack_safe():
    return "KHABAR: Shukriya, aap theek hain. Allah mehfooz rakhe."


def ack_help():
    return "KHABAR: Madad ki darkhwast mil gayi. Lead aur padosiyon ko bata diya."


def ack_ok():
    return "KHABAR: Shukriya. Aap ka jawab darj ho gaya."


def no_alert():
    return "KHABAR: Abhi koi alert nahi hai."


def all_clear():
    return "KHABAR: Khatra khatam. Sab ko ittela. Shukriya."


def joined():
    return "KHABAR: Aap 72 ghante ke liye Swat alerts par hain. Band karne ke liye STOP likhein."


def stopped():
    return "KHABAR: Aap alerts se hata diye gaye. Dobara JOIN SWAT likhein."


def stop_not_tourist():
    return "KHABAR: STOP sirf tourist ke liye hai. Madad ke liye apne lead se rabta karein."


def help_text():
    return "KHABAR: F3 MATTA (spotter), 1 theek, 2 madad, 2 3 (3 log), JOIN SWAT, STOP."


def not_spotter():
    return "KHABAR: Sirf spotter F1/F2/F3 bhej sakte hain. 1 theek, 2 madad."


def bad_place():
    return "KHABAR: Jagah samajh nahi aayi. Likhein: F3 MATTA, F3 FIZAGAT ya F3 MINGORA."


def report_received(level, place):
    return "KHABAR: %s %s report mili. Dusre spotter ya sensor ka intezar hai." % (level, place)


def not_found():
    return "KHABAR: Yeh naam ya number nahi mila."
