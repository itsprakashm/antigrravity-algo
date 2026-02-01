
import inspect
from SmartApi import SmartConnect

print("SmartConnect Init Signature:")
print(inspect.signature(SmartConnect.__init__))

print("\nSmartConnect Methods:")
methods = [m for m in dir(SmartConnect) if not m.startswith('__')]
print(methods)
