from datetime import datetime

def get_zodiac_sign(dob: str) -> str:
    birth_date = datetime.strptime(dob, '%Y-%m-%d')
    month = birth_date.month
    day = birth_date.day

    # # Define the zodiac signs with their date ranges
    zodiac_signs = [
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
        ('Capricorn', (12, 22), (12, 31))
    ]

    # Determine the zodiac sign
    for sign, start_date, end_date in zodiac_signs:
        if start_date[0] == end_date[0]:  # Sign within one month
            if month == start_date[0] and start_date[1] <= day <= end_date[1]:
                return sign
        else:  # Sign spans two months
            if (month == start_date[0] and day >= start_date[1]) or (month == end_date[0] and day <= end_date[1]):
                return sign

    # In case the date is invalid (should not happen with valid dates)
    return '' #'Invalid date'


# # Example usage
# dob = '1996-01-28'
# zodiac_sign = get_zodiac_sign(dob)
# print(f'The zodiac sign for {dob} is {zodiac_sign}')


# # # HList of zodiac signs based on the month and day:

# # 1. Aries: March 21 - April 19
# # 2. Taurus: April 20 - May 20
# # 3. Gemini: May 21 - June 20
# # 4. Cancer: June 21 - July 22
# # 5. Leo: July 23 - August 22
# # 6. Virgo: August 23 - September 22
# # 7. Libra: September 23 - October 22
# # 8. Scorpio: October 23 - November 21
# # 9. Sagittarius: November 22 - December 21
# # 10. Capricorn: December 22 - January 19
# # 11. Aquarius: January 20 - February 18
# # 12. Pisces: February 19 - March 20