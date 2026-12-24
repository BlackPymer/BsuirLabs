#include <memory>
#include <iostream>

class user
{

public:
    inline int getAge()
    {
        return age_;
    }
    inline void setAge(int age)
    {
        age_ = age;
    }

private:
    int age_;
};

int main()
{
    std::weak_ptr<user> u2; // nullptr
    {
        std::shared_ptr<user> u = std::make_shared<user>();
        u2 = u; // u2 = user, u = user;
        u->setAge(20);
    }
    std::cout << u2->getAge();
    return 0;
}

int devide(int a, int b)
{
    if (b == 0)
    {
        throw std::invalid_argument("Ошибка\n");
    }
    return a / b;
}

int main()
{
    try
    {
        int res = devide(4, 0);
        std::cout << res;
    }
    catch (const std::invalid_argument &e)
    {
        std::cout << e.what();
    }
    std::cout << "Прога продолжает работать";
}