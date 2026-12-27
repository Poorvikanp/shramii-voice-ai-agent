from datetime import date, timedelta
TOMORROW = date.today() + timedelta(days=1)
SLOTS = ["09-11", "11-13", "14-16", "16-18"]
TECHS = [(1, "Ravi"), (2, "Imran"), (3, "Suresh")]
NAMES = ["Asha","Bharat","Chitra","Deepak","Esha","Farhan","Gita","Hari","Isha","Jatin",
         "Kavya","Lokesh","Meena","Nitin"]   # 1-10 booked, 11-14 waiting
APPLIANCES = ["AC","Fridge","Washing machine","Microwave","Geyser"]
VISIT_SLOTS = ["09-11","09-11","09-11","11-13","11-13","14-16","14-16","14-16","16-18","16-18"]

# keys: successive key presses, None = no answer. speech: what the customer says next.
def c(keys, speech=""): return {"keys": keys, "speech": speech}
CALLS = {
 1: c(["7","1"], "AC not cooling, near SBI ATM, morning 9 to 11"),
 2: c([None, None]),
 3: c(["1"], "Actually, I will not be home"),
 4: c(["3"], "Come sometime after lunch, maybe"),
 5: c(["3"], "Geyser not heating, near City Park. I want 9 to 11"),
 6: c(["1"], "There is a burning smell from the appliance"),
 7: c(["1"], "Fridge leaking, near bus stand, 11 to 1. How much will the repair cost?"),
 8: c(["1"], "Do not call me again"),
 9: c(["2"]),
 10: c(["1"], "Machine ghoom nahi rahi, mandir ke paas, shaam 4 se 6"),
}
TEST_CASES = {1:1, 2:2, 3:3, 4:4, 5:5, 6:6, 7:7, 8:8}  # case -> customer id

FAQ = [
 "Visit charge: the technician visit and inspection fee is Rs 299.",
 "Warranty: completed repairs carry a 30 day service warranty.",
 "Payment: we accept UPI, cash and cards after the repair.",
 "Timings: visit slots are 09-11, 11-13, 14-16 and 16-18, Monday to Sunday.",
 "Cancellation: cancelling a visit is free.",
 "Price list: AC gas refill Rs 2500. AC general service Rs 599. Washing machine service Rs 499.",
]
