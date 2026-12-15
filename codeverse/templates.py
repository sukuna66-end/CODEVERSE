"""Code Lab starter templates (language-neutral Python source)."""
TEMPLATES = {
    "Hello": 'print("Hello, CODEVERSE!")\n',
    "Loop": 'for i in range(1, 6):\n    print(i)\n',
    "Function": 'def add(a, b):\n    return a + b\n\nprint(add(2, 3))\n',
    "Class": ('class Robot:\n    def __init__(self, name):\n        self.name = name\n\n'
              '    def greet(self):\n        return "I am " + self.name\n\nprint(Robot("Nex").greet())\n'),
    "Input": 'name = input("Name: ")\nprint("Hi,", name)\n',
}
