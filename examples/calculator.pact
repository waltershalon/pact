meta {
    name: "calculator"
    version: "1.0.0"
    domain: "math.utility"
    description: "A calculator app that performs arithmetic operations with a clean visual interface"
}

context {
    knowledge {
        "Basic arithmetic: addition, subtraction, multiplication, division"
        "Division by zero should return an error message, not crash"
        "Results should preserve decimal precision up to 10 places"
        "Display should show clean numbers — no trailing zeros"
    }
    assumptions {
        "Input numbers are valid floats"
        "Operation is one of the supported strings"
    }
}

type CalculatorResult {
    value: Float                       -> "The computed result"
    display: String[1..50]             -> "Formatted result string for display, no trailing zeros"
    expression: String                 -> "The full expression like '5 + 3 = 8'"
    error: String                      -> "Error message if operation failed, empty string if success"
}

intent calculate {
    description: "Perform an arithmetic operation on two numbers and return a formatted result"

    inputs {
        a: Float                       -> "First operand"
        b: Float                       -> "Second operand"
        operation: String              -> "One of: add, subtract, multiply, divide"
    }

    outputs {
        result: CalculatorResult
    }

    constraints {
        require: operation in ["add", "subtract", "multiply", "divide"]
            reason: "Only basic arithmetic operations are supported"

        forbid: operation == "divide" and b == 0
            else: "Cannot divide by zero"
    }

    guarantees {
        assert: calculate(5, 3, "add").result.value == 8.0
            tag: "addition_correct"
            reason: "5 + 3 must equal 8"

        assert: calculate(10, 4, "subtract").result.value == 6.0
            tag: "subtraction_correct"
            reason: "10 - 4 must equal 6"

        assert: calculate(7, 3, "multiply").result.value == 21.0
            tag: "multiplication_correct"
            reason: "7 * 3 must equal 21"

        assert: calculate(10, 4, "divide").result.value == 2.5
            tag: "division_correct"
            reason: "10 / 4 must equal 2.5"

        assert: all(r.result.expression != "" for r in [calculate(1, 1, "add")])
            tag: "expression_formatted"
            reason: "Every result must include the expression string"

        assert: all(r.result.error == "" for r in [calculate(1, 1, "add"), calculate(5, 2, "multiply")])
            tag: "no_errors_on_valid"
            reason: "Valid operations must not produce errors"
    }
}
