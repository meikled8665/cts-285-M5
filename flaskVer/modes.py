import random

import dataFuncs
import problems


def ansChecker(problemID, answer):
    problem = problems.loadProb(problemID)
    left, operation, right = problem.split()
    if operation == "/":
        dividend = int(left)
        divisor = int(right)
        if divisor == 0:
            raise ValueError("Cannot divide by zero.")
        quotient, remainder = divmod(dividend, divisor)
        return answer == (quotient, remainder), f"{quotient} R {remainder}"
    correctAnswer = problems.solveProb(problem)
    return answer == correctAnswer, correctAnswer


def numGuess():
    number = random.randint(0, 100)
    return {
        "number": number,
        "low": random.randint(0, number),
        "high": random.randint(number, 100),
    }


def checkGuess(guess, number, low=0, high=100):
    if guess == number:
        return {"status": "correct", "low": low, "high": high}
    if guess < number:
        low = guess
        high = random.randint(number, high)
    else:
        high = guess
        low = random.randint(low, number)
    return {"status": "higher" if guess < number else "lower", "low": low, "high": high}


def memBank(userID):
    return dataFuncs.loadTable("bank", userID)
