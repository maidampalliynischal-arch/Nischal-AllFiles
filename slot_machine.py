import random


def roll():
    return[random.choice(['🔔', '🍋', '🍒','🍌', '⭐']) for _ in range(3)]
def print_row():
    print(" | ".join(roll()))
def check(roll, bet):
    if roll[0] == roll[1] == roll[2]:
        if roll[0] == "🔔":
            return bet*10
        elif roll[0] == "🍋":
            return bet*5
        elif roll[0] == "🍒":
            return bet*3
        elif roll[0] == "🍌":
            return bet*2
        elif roll[0] == "⭐":
            return bet*100
    else:
        print("You lost!")

def main():
    global balance
    balance = int(input("Enter your starting balance: "))
    print("Welcome to the game!")
    print("symbols: 🔔 🍋 🍒 🍌 ⭐")
    print("Your balance is: ", balance)
    while True:
        bet = int(input("place your bet: "))
        roll_result = roll()
        print_row()
        balance += check(roll_result, bet) if check(roll_result, bet) else -bet
        print("Your balance is: ", balance)
        if balance <= 0:
            print("You have no more money left!")  
            break
        else:
            play_again = input("Do you want to play again? (y/n): ")
            if play_again.lower() != "y":
                print("Thanks for playing!")
                break

if __name__ == "__main__":
    main()


