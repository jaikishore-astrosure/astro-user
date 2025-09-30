from datetime import datetime

# def get_zodiac_sign(dob: str) -> str:
#     birth_date = datetime.strptime(dob, '%Y-%m-%d')
#     month = birth_date.month
#     day = birth_date.day

#     # # Define the zodiac signs with their date ranges
#     zodiac_signs = [
#         ('Capricorn', (1, 1), (1, 19)),
#         ('Aquarius', (1, 20), (2, 18)),
#         ('Pisces', (2, 19), (3, 20)),
#         ('Aries', (3, 21), (4, 19)),
#         ('Taurus', (4, 20), (5, 20)),
#         ('Gemini', (5, 21), (6, 20)),
#         ('Cancer', (6, 21), (7, 22)),
#         ('Leo', (7, 23), (8, 22)),
#         ('Virgo', (8, 23), (9, 22)),
#         ('Libra', (9, 23), (10, 22)),
#         ('Scorpio', (10, 23), (11, 21)),
#         ('Sagittarius', (11, 22), (12, 21)),
#         ('Capricorn', (12, 22), (12, 31))
#     ]

#     # Determine the zodiac sign
#     for sign, start_date, end_date in zodiac_signs:
#         if start_date[0] == end_date[0]:  # Sign within one month
#             if month == start_date[0] and start_date[1] <= day <= end_date[1]:
#                 return sign
#         else:  # Sign spans two months
#             if (month == start_date[0] and day >= start_date[1]) or (month == end_date[0] and day <= end_date[1]):
#                 return sign

#     # In case the date is invalid (should not happen with valid dates)
#     return '' #'Invalid date'


# Western (Tropical) zodiac
TROPICAL_ZODIACS = [
    ('Capricorn', (1, 1), (1, 19)),
    ('Aquarius', (1, 20), (2, 18)),
    ('Pisces', (2, 19), (3, 20)),
    ('Aries', (3, 21), (4, 19)),
    ('Taurus', (4, 20), (5, 20)),
    ('Gemini', (5, 21), (6, 20)),
    ('Cancer', (6, 21), (7, 22)),
    ('Leo', (7, 23), (8, 22)),
    ('Virgo', (8, 23), (9, 22)),
    ('Libra', (9, 23), (10, 22)),
    ('Scorpio', (10, 23), (11, 21)),
    ('Sagittarius', (11, 22), (12, 21)),
    ('Capricorn', (12, 22), (12, 31)),
]

# Vedic (Sidereal) zodiac
SIDEREAL_ZODIACS = [
    ('Capricorn', (1, 14), (2, 12)),
    ('Aquarius', (2, 13), (3, 14)),
    ('Pisces', (3, 15), (4, 13)),
    ('Aries', (4, 14), (5, 14)),
    ('Taurus', (5, 15), (6, 14)),
    ('Gemini', (6, 15), (7, 14)),
    ('Cancer', (7, 15), (8, 15)),
    ('Leo', (8, 16), (9, 15)),
    ('Virgo', (9, 16), (10, 15)),
    ('Libra', (10, 16), (11, 14)),
    ('Scorpio', (11, 15), (12, 14)),
    ('Sagittarius', (12, 15), (1, 13)),
]

def get_zodiac_sign(dob: str, system: str = 'vedic') -> str:
    birth_date = datetime.strptime(dob, '%Y-%m-%d')
    month = birth_date.month
    day = birth_date.day

    zodiac_signs = SIDEREAL_ZODIACS if system == 'vedic' else TROPICAL_ZODIACS

    for sign, start_date, end_date in zodiac_signs:
        if start_date[0] == end_date[0]:  # within one month
            if month == start_date[0] and start_date[1] <= day <= end_date[1]:
                return sign
        else:  # spans two months
            if (month == start_date[0] and day >= start_date[1]) or \
               (month == end_date[0] and day <= end_date[1]):
                return sign
    return 'Unknown'


# result = get_zodiac_sign('1983-07-01')
# print(f"==>> result: {result}")

# result = get_zodiac_sign('1983-07-01', 'vedic')
# print(f"==>> result: {result}")

# result = get_zodiac_sign('1983-07-01', 'western')
# print(f"==>> result: {result}")

# # # Example usage
# # dob = '1996-01-28'
# # zodiac_sign = get_zodiac_sign(dob)
# # print(f'The zodiac sign for {dob} is {zodiac_sign}')


# # # # HList of zodiac signs based on the month and day:

# # # 1. Aries: March 21 - April 19
# # # 2. Taurus: April 20 - May 20
# # # 3. Gemini: May 21 - June 20
# # # 4. Cancer: June 21 - July 22
# # # 5. Leo: July 23 - August 22
# # # 6. Virgo: August 23 - September 22
# # # 7. Libra: September 23 - October 22
# # # 8. Scorpio: October 23 - November 21
# # # 9. Sagittarius: November 22 - December 21
# # # 10. Capricorn: December 22 - January 19
# # # 11. Aquarius: January 20 - February 18
# # # 12. Pisces: February 19 - March 20

# # Aries ♈ - March 21 to April 19
# # Taurus ♉ - April 20 to May 20
# # Gemini ♊ - May 21 to June 20
# # Cancer ♋ - June 21 to July 22
# # Leo ♌ - July 23 to August 22
# # Virgo ♍ - August 23 to September 22
# # Libra ♎ - September 23 to October 22
# # Scorpio ♏ - October 23 to November 21
# # Sagittarius ♐ - November 22 to December 21
# # Capricorn ♑ - December 22 to January 19
# # Aquarius ♒ - January 20 to February 18
# # Pisces ♓ - February 19 to March 20
