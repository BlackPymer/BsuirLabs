#include <sc-memory/test/sc_test.hpp>

#include <sc-memory/sc_memory.hpp>

#include "agent/search_working_time_records_agent.hpp"
#include "keynodes/working_time_keynodes.hpp"

class WorkingTimeRecordsAgentTest : public ScMemoryTest
{
protected:
    void SetUp() override
    {
        ScMemoryTest::SetUp();
        m_ctx->SubscribeAgent<SearchWorkingTimeRecordsAgent>();
    }

    void TearDown() override
    {
        m_ctx->UnsubscribeAgent<SearchWorkingTimeRecordsAgent>();
        ScMemoryTest::TearDown();
    }
};

namespace
{

void GenerateRelation(
    ScMemoryContext & context,
    ScAddr const & from,
    ScAddr const & to,
    ScAddr const & relation)
{
    ScAddr const arcAddr =
        context.GenerateConnector(ScType::ConstCommonArc, from, to);
    context.GenerateConnector(ScType::ConstPermPosArc, relation, arcAddr);
}

void GenerateClassMembership(
    ScMemoryContext & context,
    ScAddr const & classAddr,
    ScAddr const & instanceAddr)
{
    context.GenerateConnector(ScType::ConstPermPosArc, classAddr, instanceAddr);
}

ScAddr GenerateDepartment(ScMemoryContext & context)
{
    ScAddr const department = context.GenerateNode(ScType::ConstNode);
    GenerateClassMembership(
        context, WorkingTimeKeynodes::concept_department, department);
    return department;
}

ScAddr GeneratePosition(ScMemoryContext & context)
{
    ScAddr const position = context.GenerateNode(ScType::ConstNode);
    GenerateClassMembership(
        context, WorkingTimeKeynodes::concept_position, position);
    return position;
}

ScAddr GenerateSchedule(ScMemoryContext & context)
{
    ScAddr const schedule = context.GenerateNode(ScType::ConstNode);
    GenerateClassMembership(
        context, WorkingTimeKeynodes::concept_schedule, schedule);
    return schedule;
}

ScAddr GenerateEmployee(
    ScMemoryContext & context,
    ScAddr const & department,
    ScAddr const & position,
    ScAddr const & schedule)
{
    ScAddr const employee = context.GenerateNode(ScType::ConstNode);
    GenerateClassMembership(
        context, WorkingTimeKeynodes::concept_employee, employee);
    GenerateRelation(
        context,
        employee,
        department,
        WorkingTimeKeynodes::nrel_works_in);
    GenerateRelation(
        context,
        employee,
        position,
        WorkingTimeKeynodes::nrel_has_position);
    if (schedule.IsValid())
    {
        GenerateRelation(
            context,
            employee,
            schedule,
            WorkingTimeKeynodes::nrel_has_schedule);
    }
    return employee;
}

size_t CountMembership(
    ScMemoryContext & context,
    ScAddr const & structureAddr,
    ScAddr const & elementAddr)
{
    size_t count = 0;
    ScIterator3Ptr const iterator = context.CreateIterator3(
        structureAddr, ScType::ConstPermPosArc, elementAddr);
    while (iterator->Next())
        ++count;
    return count;
}

bool ResultHasClassArc(
    ScMemoryContext & context,
    ScStructure const & result,
    ScAddr const & classAddr,
    ScAddr const & instanceAddr)
{
    ScIterator3Ptr const iterator = context.CreateIterator3(
        classAddr, ScType::ConstPermPosArc, instanceAddr);
    while (iterator->Next())
        if (context.CheckConnector(
                result, iterator->Get(1), ScType::ConstPermPosArc))
            return true;
    return false;
}

}  // namespace

TEST_F(WorkingTimeRecordsAgentTest, ReturnsMatchingEmployeesWithSchedule)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const position = GeneratePosition(*m_ctx);
    ScAddr const schedule = GenerateSchedule(*m_ctx);

    ScAddr const first = GenerateEmployee(
        *m_ctx, department, position, schedule);
    ScAddr const second = GenerateEmployee(
        *m_ctx, department, position, schedule);

    ScAddr const otherPosition = GeneratePosition(*m_ctx);
    ScAddr const wrongPosition = GenerateEmployee(
        *m_ctx, department, otherPosition, schedule);

    ScAddr const withoutSchedule = GenerateEmployee(
        *m_ctx, department, position, ScAddr::Empty);

    ScAddr const otherDepartment = GenerateDepartment(*m_ctx);
    ScAddr const otherDeptEmployee = GenerateEmployee(
        *m_ctx, otherDepartment, position, schedule);

    ScAction action = m_ctx->GenerateAction(
        WorkingTimeKeynodes::action_search_working_time_records_cpp);
    action.SetArguments(department, position);

    EXPECT_TRUE(action.InitiateAndWait());
    EXPECT_TRUE(action.IsFinishedSuccessfully());

    ScStructure const result = action.GetResult();
    EXPECT_FALSE(result.IsEmpty());
    EXPECT_TRUE(result.Has(WorkingTimeKeynodes::concept_employee));
    EXPECT_TRUE(result.Has(schedule));
    EXPECT_TRUE(result.Has(first));
    EXPECT_TRUE(result.Has(second));
    EXPECT_FALSE(result.Has(wrongPosition));
    EXPECT_FALSE(result.Has(withoutSchedule));
    EXPECT_FALSE(result.Has(otherDeptEmployee));

    EXPECT_EQ(CountMembership(*m_ctx, result, first), 1u);
    EXPECT_EQ(CountMembership(*m_ctx, result, second), 1u);
    EXPECT_EQ(CountMembership(*m_ctx, result, schedule), 1u);

    // В результат включены не только узлы, но и дуги принадлежности классам.
    EXPECT_TRUE(ResultHasClassArc(
        *m_ctx, result, WorkingTimeKeynodes::concept_employee, first));
    EXPECT_TRUE(ResultHasClassArc(
        *m_ctx, result, WorkingTimeKeynodes::concept_employee, second));
    EXPECT_TRUE(ResultHasClassArc(
        *m_ctx, result, WorkingTimeKeynodes::concept_schedule, schedule));
}

TEST_F(WorkingTimeRecordsAgentTest, ReturnsEmptyResultWithoutMatchingEmployees)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const position = GeneratePosition(*m_ctx);

    ScAction action = m_ctx->GenerateAction(
        WorkingTimeKeynodes::action_search_working_time_records_cpp);
    action.SetArguments(department, position);

    EXPECT_TRUE(action.InitiateAndWait());
    EXPECT_TRUE(action.IsFinishedSuccessfully());

    ScStructure const result = action.GetResult();
    EXPECT_TRUE(result.Has(WorkingTimeKeynodes::concept_employee));
    EXPECT_EQ(result.GetPower(), 1u);
}

TEST_F(WorkingTimeRecordsAgentTest, ExcludesEmployeeWithoutSchedule)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const position = GeneratePosition(*m_ctx);
    ScAddr const employeeWithoutSchedule = GenerateEmployee(
        *m_ctx, department, position, ScAddr::Empty);

    ScAction action = m_ctx->GenerateAction(
        WorkingTimeKeynodes::action_search_working_time_records_cpp);
    action.SetArguments(department, position);

    EXPECT_TRUE(action.InitiateAndWait());
    EXPECT_TRUE(action.IsFinishedSuccessfully());

    ScStructure const result = action.GetResult();
    EXPECT_TRUE(result.Has(WorkingTimeKeynodes::concept_employee));
    EXPECT_FALSE(result.Has(employeeWithoutSchedule));
    EXPECT_EQ(result.GetPower(), 1u);
}

TEST_F(WorkingTimeRecordsAgentTest, FailsWithoutArguments)
{
    ScAction action = m_ctx->GenerateAction(
        WorkingTimeKeynodes::action_search_working_time_records_cpp);
    action.InitiateAndWait();

    EXPECT_TRUE(action.IsFinishedWithError());
}

TEST_F(WorkingTimeRecordsAgentTest, FailsForInvalidDepartmentClass)
{
    ScAddr const invalidArg = m_ctx->GenerateNode(ScType::ConstNode);
    ScAddr const position = GeneratePosition(*m_ctx);

    ScAction action = m_ctx->GenerateAction(
        WorkingTimeKeynodes::action_search_working_time_records_cpp);
    action.SetArguments(invalidArg, position);
    action.InitiateAndWait();

    EXPECT_TRUE(action.IsFinishedWithError());
}

TEST_F(WorkingTimeRecordsAgentTest, FailsForInvalidPositionClass)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const invalidArg = m_ctx->GenerateNode(ScType::ConstNode);

    ScAction action = m_ctx->GenerateAction(
        WorkingTimeKeynodes::action_search_working_time_records_cpp);
    action.SetArguments(department, invalidArg);
    action.InitiateAndWait();

    EXPECT_TRUE(action.IsFinishedWithError());
}

TEST_F(WorkingTimeRecordsAgentTest, RepeatedRequestReturnsSameResult)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const position = GeneratePosition(*m_ctx);
    ScAddr const schedule = GenerateSchedule(*m_ctx);
    ScAddr const employee = GenerateEmployee(
        *m_ctx, department, position, schedule);

    auto run = [&]() {
        ScAction action = m_ctx->GenerateAction(
            WorkingTimeKeynodes::action_search_working_time_records_cpp);
        action.SetArguments(department, position);
        EXPECT_TRUE(action.InitiateAndWait());
        EXPECT_TRUE(action.IsFinishedSuccessfully());
        return action.GetResult();
    };

    ScStructure const first = run();
    ScStructure const second = run();

    EXPECT_EQ(first.GetPower(), second.GetPower());
    EXPECT_TRUE(first.Has(schedule));
    EXPECT_TRUE(second.Has(schedule));
    EXPECT_TRUE(first.Has(employee));
    EXPECT_TRUE(second.Has(employee));
    EXPECT_EQ(CountMembership(*m_ctx, first, employee), 1u);
    EXPECT_EQ(CountMembership(*m_ctx, second, employee), 1u);
}