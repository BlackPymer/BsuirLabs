#include <vector>
#include <string>
#include <memory>
class User
{
public:
    User(std::string name)
    {
        name_ = name;
    }
    User() {}
    std::string getName() const
    {
        return name_;
    }

private:
    std::string name_;
};

class StudyingMaterial
{
public:
    StudyingMaterial(std::string name, std::string topic)
    {
        name_ = name;
        topic_ = topic;
    }

private:
    std::string name_;
    std::string topic_;
};

class Attempt
{
public:
    Attempt(std::shared_ptr<User> user, std::shared_ptr<StudyingMaterial> material)
    {
        user_ = user;
        material_ = material;
        result_ = NOT_FINISHED;
    }

    void finish(Result r)
    {
        if (r != NOT_FINISHED && result_ == NOT_FINISHED)
            result_ = r;
    }

    Result getResult() const
    {
        return result_;
    }
    std::shared_ptr<User> getUser() const
    {
        return user_;
    }
    std::shared_ptr<StudyingMaterial> getMaterial() const
    {
        return material_;
    }

    std::shared_ptr<User> getUser() const
    {
        return user_;
    }

private:
    std::shared_ptr<User> user_;
    std::shared_ptr<StudyingMaterial> material_;
    Result result_;
};

enum Result
{
    ACCEPTED,
    WRONG,
    NOT_FINISHED
};

class History
{
public:
    History()
    {
        attempts_ = std::vector<std::shared_ptr<Attempt>>();
    }
    void addAttempt(std::shared_ptr<Attempt> attempt)
    {
        attempts_.push_back(attempt);
    }
    std::vector<std::shared_ptr<Attempt>> getHistory(std::shared_ptr<User> user)
    {
        std::vector<std::shared_ptr<Attempt>> history;
        for (auto attempt : attempts_)
        {
            if (attempt->getUser()->getName() == user->getName())
            {
                history.push_back(attempt);
            }
        }
        return history;
    }
    std::vector<std::shared_ptr<Attempt>> getHistory()
    {
        return attempts_;
    }

private:
    std::vector<std::shared_ptr<Attempt>> attempts_;
};

class System
{
public:
    System(std::shared_ptr<History> history, std::vector<std::shared_ptr<StudyingMaterial>> materials, std::vector<std::shared_ptr<User>> users)
    {
        history_ = history;
        materials_ = materials;
    }

    void addMaterial(std::shared_ptr<StudyingMaterial> material)
    {
        materials_.push_back(material);
    }

    void registerUser(std::string name)
    {
        users_.push_back(std::make_shared<User>(name));
    }

    void makeAttempt(std::shared_ptr<User> user, std::shared_ptr<StudyingMaterial> material)
    {
        history_->addAttempt(std::make_shared<Attempt>(user, material));
    }

    void finishAttemptWithResult(std::string user_name, Result res)
    {
        for (auto &attempt : history_->getHistory())
        {
            if (attempt->getUser()->getName() == user_name)
            {
                attempt->finish(res);
                return;
            }
        }
    }

private:
    std::shared_ptr<History> history_;
    std::vector<std::shared_ptr<StudyingMaterial>> materials_;
    std::vector<std::shared_ptr<User>> users_;
};
