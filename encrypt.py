import random
import string

chars = " " + string.punctuation + string.ascii_letters + string.digits
chars = list(chars)
key = chars.copy()

random.shuffle(key)
print(chars)
print(key)

#encrypt
plain = input("enter in plain text: ")
cipher = "" 
for letter in plain: 
    index = chars.index(letter)
    cipher += key[index]

print(f"Original message: {plain}")
print(f"Encrypted message: {cipher}")

#decrypt
cipher = input("enter the encrypted text: ")
plain = "" 
for letter in cipher: 
    index = key.index(letter)
    plain += chars[index]

print(f"Encrypted message: {cipher}")
print(f"Original message: {plain}")
