def even(num):
    for i in range(1, num+1):
        if i%2==0:
            yield i
nums=int(input("enter a number : "))            
for n in even(nums):
    print(n)