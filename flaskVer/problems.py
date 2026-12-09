import ast
import math
import operator
import random
import re

def genID():
    op = random.randint(0, 3)
    if op == 1:
        num1 = random.randint(0, 99)
        num2 = random.randint(0, num1)
    elif op == 3:
        num1 = random.randint(0, 99)
        num2 = random.randint(2, 99)
        if num1 % num2 == 0:
            num1 = num1 + 1 if num1 < 99 else num1 - 1
            if num1 % num2 == 0:
                num1 -= 1
    else:
        num1 = random.randint(0, 99)
        num2 = random.randint(0, 99)

    return calcID(num1, num2, {0: "+", 1: "-", 2: "*", 3: "/"}[op])


def calcID(num1, num2, op):
    operators = {"+": 0, "-": 1, "*": 2, "/": 3}
    if not isinstance(op, str) or op not in operators:
        raise ValueError("Invalid operator.")
    if (
        isinstance(num1, bool)
        or isinstance(num2, bool)
        or not isinstance(num1, int)
        or not isinstance(num2, int)
        or num1 < 0
        or num2 < 0
    ):
        raise ValueError("Calculator problem operands must be non-negative integers.")
    if op == "-" and num1 < num2:
        raise ValueError("Subtraction problems must not have negative answers.")
    if op == "/" and num2 == 0:
        raise ValueError("Division problems must have a non-zero divisor.")

    hexNum1 = format(num1, "x")
    hexNum2 = format(num2, "x")
    if len(hexNum1) > 9 or len(hexNum2) > 9:
        raise ValueError("Calculator operands are too large.")
    return f"{operators[op]}{len(hexNum1)}{hexNum1}{len(hexNum2)}{hexNum2}"


def loadProb(id):
    if not isinstance(id, (str, int)):
        raise ValueError("Invalid problem ID.")
    strID = str(id)
    try:
        opCode = int(strID[0])
        len1 = int(strID[1])
        firstStart = 2
        firstEnd = firstStart + len1
        num1H = strID[firstStart:firstEnd]
        len2 = int(strID[firstEnd])
        secondStart = firstEnd + 1
        num2H = strID[secondStart:secondStart + len2]
        if (
            opCode not in range(4)
            or len1 < 1
            or len2 < 1
            or len(num1H) != len1
            or len(num2H) != len2
            or len(strID) != secondStart + len2
            or any(character not in "0123456789abcdefABCDEF" for character in num1H + num2H)
        ):
            raise ValueError
        num1 = int(num1H, 16)
        num2 = int(num2H, 16)
        if (opCode == 1 and num1 < num2) or (opCode == 3 and num2 == 0):
            raise ValueError
    except (IndexError, TypeError, ValueError) as error:
        raise ValueError("Invalid problem ID.") from error

    operators = {0: "+", 1: "-", 2: "*", 3: "/"}
    return f"{num1} {operators[opCode]} {num2}"

def solveProb(prob):
    if not isinstance(prob, str):
        raise ValueError("Invalid problem.")
    try:
        tree = ast.parse(prob.replace("×", "*").replace("÷", "/"), mode="eval")
    except SyntaxError as error:
        raise ValueError("Invalid problem.") from error

    def evaluate(node):
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if (
            isinstance(node, ast.Constant)
            and type(node.value) in (int, float)
            and (type(node.value) is int or math.isfinite(node.value))
        ):
            if node.value < 0:
                raise ValueError("Negative numbers are not supported.")
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            if isinstance(node.op, ast.USub):
                raise ValueError("Negative numbers are not supported.")
            return value
        if isinstance(node, ast.BinOp):
            functions = {
                ast.Add: operator.add,
                ast.Sub: operator.sub,
                ast.Mult: operator.mul,
                ast.Div: operator.truediv,
            }
            function = functions.get(type(node.op))
            if function is None:
                raise ValueError("Invalid operator.")
            left = evaluate(node.left)
            right = evaluate(node.right)
            if isinstance(node.op, ast.Div) and right == 0:
                raise ValueError("Cannot divide by zero.")
            if isinstance(node.op, ast.Sub) and left < right:
                raise ValueError("Negative numbers are not supported.")
            if (
                type(left) is int
                and type(right) is int
                and left >= 0
                and right >= 0
            ):
                try:
                    problemID = calcID(left, right, {
                        ast.Add: "+",
                        ast.Sub: "-",
                        ast.Mult: "*",
                        ast.Div: "/",
                    }[type(node.op)])
                except ValueError:
                    return function(left, right)
                encodedProblem = loadProb(problemID).split()
                encodedLeft, encodedOperator, encodedRight = encodedProblem
                encodedLeft = int(encodedLeft)
                encodedRight = int(encodedRight)
                if encodedOperator == "+":
                    return encodedLeft + encodedRight
                if encodedOperator == "-":
                    result = encodedLeft - encodedRight
                    if result < 0:
                        raise ValueError("Negative numbers are not supported.")
                    return result
                if encodedOperator == "*":
                    return encodedLeft * encodedRight
                if encodedRight == 0:
                    raise ValueError("Cannot divide by zero.")
                return encodedLeft / encodedRight
            try:
                result = function(left, right)
            except ZeroDivisionError:
                raise ValueError("Cannot divide by zero.") from None
            except OverflowError as error:
                raise ValueError("The result is too large.") from error
            if result < 0:
                raise ValueError("Negative numbers are not supported.")
            return result
        raise ValueError("Use numbers and the +, -, *, or / operators only.")

    result = evaluate(tree)
    if isinstance(result, float) and not math.isfinite(result):
        raise ValueError("The result is not a finite number.")
    return result


def calculate(expression):
    if not isinstance(expression, str) or len(expression) > 200:
        raise ValueError("Enter a calculation under 200 characters.")
    return solveProb(expression)


def getUserAns(answer):
    if isinstance(answer, bool) or answer is None:
        raise ValueError("Enter a numeric answer.")
    if isinstance(answer, str):
        remainderAnswer = re.fullmatch(r"\s*(\d+)\s*[rR]\s*(\d+)\s*", answer)
        if remainderAnswer:
            return tuple(map(int, remainderAnswer.groups()))
    try:
        value = float(answer)
    except (OverflowError, TypeError, ValueError) as error:
        raise ValueError("Enter a numeric answer.") from error
    if not math.isfinite(value):
        raise ValueError("Enter a finite numeric answer.")
    if value < 0:
        raise ValueError("Negative numbers are not supported.")
    return int(value) if value.is_integer() else value


def displayProb(prob):
    return str(prob)