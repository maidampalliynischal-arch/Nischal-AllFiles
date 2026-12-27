import random as ra
num =  ra.randint(1, 101)
count = 0
guess = int(input("enter a num between (0-100): "))
if guess >= 0 and guess <=100:
    game = True
    while game:
        count += 1
        if guess<1 or guess > 100:
            print("invalid")
            game = False
        elif guess == num:
            print(f"you guessed correct in {count} times")
            game = False
        elif guess > num:
            print("your number is greater than req")
            guess = int(input("guess another num"))
        elif guess < num:
            print("your num is smaller than req")
            guess = int(input("guess another num"))
else:
    print("your number is invalid")