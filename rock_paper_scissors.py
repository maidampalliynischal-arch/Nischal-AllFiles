import random
hands = ["rock", "paper", "scissors"]

wins = {
    "rock" : "paper",
    "paper" : "scissors",
    "scissors" : "rock"
}
while(1):
    user = input("choose rock or paper or scissors: ")

    dd = random.choice(hands)

    if dd == user:
        print("tie!")
    elif wins[user] == dd:
        print("you lose!")
    else:
        print("you win!")