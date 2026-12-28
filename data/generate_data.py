"""Create the synthetic customer messages. No real customer data is used.

The test set uses phrases that never appear in the training set, so the score
measures wording the model has not seen, not memorised templates.
"""
import csv
import random
from pathlib import Path

PHRASES = {
    "billing": (
        [
            "I was charged twice for order {o}", "my card was billed the wrong amount for the {i}",
            "the invoice for order {o} shows an extra fee", "why is there an unknown charge on my statement",
            "the discount code was not applied to my bill", "I need a copy of the invoice for my {i}",
            "payment failed but the money left my bank", "you took the payment two times on {d}",
            "the tax on my invoice looks wrong", "I paid but the order still says unpaid",
            "my instalment payment was charged early", "please explain the service fee on my receipt",
            "the price at checkout was different from the amount charged", "I was billed for an order I cancelled",
            "the receipt for order {o} has the wrong total", "my credit card payment keeps getting declined",
            "can I change the payment method for order {o}", "there is a double payment on my card for the {i}",
        ],
        [
            "I see two charges for the same {i}", "the total on the invoice does not match what I paid",
            "money was deducted but my payment is not showing", "an extra fee was added to my card on {d}",
            "please send me the receipt for order {o}", "my promo discount is missing from the bill",
            "why did you charge my bank account again", "the payment page declined my card",
        ],
    ),
    "delivery": (
        [
            "my parcel has not arrived yet", "where is my order {o}", "the tracking page has not updated since {d}",
            "the courier left my package at the wrong house", "my {i} was supposed to be delivered on {d}",
            "the driver never came to deliver the {i}", "how long does shipping take", "delivery of order {o} is late",
            "the tracking number does not work", "can I change the delivery address for order {o}",
            "the package says delivered but I did not receive it", "the courier did not call before coming",
            "when will my {i} be shipped", "my shipment is stuck at the warehouse",
            "I want to pick a different delivery day", "the parcel went to my old address",
            "order {o} has not been dispatched", "is express shipping available for the {i}",
        ],
        [
            "I am still waiting for my {i} to arrive", "tracking shows no movement for order {o}",
            "the courier says delivered but there is no parcel here", "my package is late, it was due on {d}",
            "has order {o} been shipped", "please deliver to a different address",
            "the delivery driver could not find my house", "when does my shipment get here",
        ],
    ),
    "returns": (
        [
            "I want to return the {i}", "the {i} arrived broken", "I received the wrong size {i}",
            "the {i} is faulty and I want a replacement", "how do I send back the {i} from order {o}",
            "the {i} stopped working after one day", "can I exchange the {i} for another colour",
            "the item is damaged and the box was open", "you sent me the wrong product",
            "the {i} does not match the description", "I need a return label for order {o}",
            "what is your return policy", "the {i} has a crack in it", "I changed my mind and want to send it back",
            "a part of the {i} is missing", "the {i} is defective, please replace it",
            "how many days do I have to return an item", "I would like to exchange a gift",
        ],
        [
            "the {i} is broken and I want to send it back", "I got a different product from the one I ordered",
            "please replace my damaged {i}", "the {i} does not fit, can I exchange it",
            "how can I return order {o}", "the {i} came with a missing part",
            "my new {i} is faulty and does not turn on", "is it too late to return a gift",
        ],
    ),
    "account": (
        [
            "I cannot log in to my account", "I forgot my password", "the reset email never came",
            "please delete my account", "how do I change my email address on my profile",
            "my account is locked", "I did not get the verification code", "someone else used my account",
            "I want to update my phone number in my profile", "the app keeps logging me out",
            "I cannot sign up with my email", "how do I turn off marketing emails",
            "my username is not recognised", "I want to close my profile", "two factor login is not working",
            "the website says my password is wrong", "I have two accounts and want to merge them",
            "I think my login was hacked",
        ],
        [
            "I am locked out and cannot sign in", "the password reset link does not work",
            "please remove my profile and all my data", "I need to update the email on my account",
            "the verification code never arrives when I log in", "I think someone hacked my profile",
            "login fails every time in the app", "stop sending me marketing emails",
        ],
    ),
}
OPEN = ["", "Hi, ", "Hello, ", "Good morning, ", "Hi team, ", "Please help, "]
CLOSE = ["", ".", ". Thanks", ". Please reply soon", ". This is urgent", ". I am not happy about this"]
ITEMS = ["headphones", "kettle", "backpack", "desk lamp", "running shoes", "phone case", "keyboard", "jacket"]
DAYS = ["Monday", "Tuesday", "Friday", "the 5th", "the 12th", "last week"]


def make(split, per_class, rng):
    rows = []
    for label, phrases in PHRASES.items():
        for n in range(per_class):
            pool = phrases[split]
            text = pool[n % len(pool)].format(o=f"OR-{rng.randint(10000, 99999)}", i=rng.choice(ITEMS), d=rng.choice(DAYS))
            rows.append((rng.choice(OPEN) + text + rng.choice(CLOSE), label))
    rng.shuffle(rows)
    return rows


if __name__ == "__main__":
    rng = random.Random(42)
    for name, split, count in (("train", 0, 150), ("test", 1, 40)):
        path = Path(__file__).parent / f"{name}.csv"
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(["text", "label"])
            writer.writerows(make(split, count, rng))
        print("wrote", path)
