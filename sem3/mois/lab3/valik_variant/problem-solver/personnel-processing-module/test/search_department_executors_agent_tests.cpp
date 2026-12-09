#include <sc-memory/test/sc_test.hpp>

#include <sc-memory/sc_memory.hpp>

#include "agent/search_department_executors_agent.hpp"
#include "keynodes/personnel_keynodes.hpp"

class DepartmentExecutorsAgentTest : public ScMemoryTest
{
protected:
    void SetUp() override
    {
        ScMemoryTest::SetUp();
        m_ctx->SubscribeAgent<SearchDepartmentExecutorsAgent>();
    }

    void TearDown() override
    {
        m_ctx->UnsubscribeAgent<SearchDepartmentExecutorsAgent>();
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
        context, PersonnelKeynodes::concept_department, department);
    return department;
}

ScAddr GeneratePosition(ScMemoryContext & context)
{
    ScAddr const position = context.GenerateNode(ScType::ConstNode);
    GenerateClassMembership(
        context, PersonnelKeynodes::concept_position, position);
    return position;
}

ScAddr GenerateHead(
    ScMemoryContext & context,
    ScAddr const & department)
{
    ScAddr const head = context.GenerateNode(ScType::ConstNode);
    GenerateClassMembership(
        context, PersonnelKeynodes::concept_employee, head);
    GenerateRelation(
        context,
        head,
        department,
        PersonnelKeynodes::nrel_is_head_of);
    return head;
}

ScAddr GenerateEmployee(
    ScMemoryContext & context,
    ScAddr const & department,
    ScAddr const & position,
    ScAddr const & supervisor,
    bool staff = true)
{
    ScAddr const employee = context.GenerateNode(ScType::ConstNode);
    GenerateClassMembership(
        context, PersonnelKeynodes::concept_employee, employee);
    if (staff)
    {
        GenerateClassMembership(
            context, PersonnelKeynodes::concept_staff_employee, employee);
    }
    GenerateRelation(
        context,
        employee,
        department,
        PersonnelKeynodes::nrel_works_in);
    GenerateRelation(
        context,
        employee,
        position,
        PersonnelKeynodes::nrel_holds_position);
    if (supervisor.IsValid())
    {
        GenerateRelation(
            context,
            employee,
            supervisor,
            PersonnelKeynodes::nrel_has_supervisor);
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

}  // namespace

TEST_F(DepartmentExecutorsAgentTest, ReturnsMatchingStaffEmployees)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const position = GeneratePosition(*m_ctx);
    ScAddr const head = GenerateHead(*m_ctx, department);

    ScAddr const first = GenerateEmployee(
        *m_ctx, department, position, head);
    ScAddr const second = GenerateEmployee(
        *m_ctx, department, position, head);

    ScAddr const otherPosition = GeneratePosition(*m_ctx);
    ScAddr const wrongPosition = GenerateEmployee(
        *m_ctx, department, otherPosition, head);

    ScAddr const otherSupervisor = GenerateEmployee(
        *m_ctx, department, position, ScAddr::Empty);
    GenerateRelation(
        *m_ctx,
        otherSupervisor,
        m_ctx->GenerateNode(ScType::ConstNode),
        PersonnelKeynodes::nrel_has_supervisor);

    ScAddr const partTimer = GenerateEmployee(
        *m_ctx, department, position, head, false);

    ScAction action = m_ctx->GenerateAction(
        PersonnelKeynodes::action_search_department_executors_cpp);
    action.SetArguments(department, position);

    EXPECT_TRUE(action.InitiateAndWait());
    EXPECT_TRUE(action.IsFinishedSuccessfully());

    ScStructure const result = action.GetResult();
    EXPECT_FALSE(result.IsEmpty());
    EXPECT_TRUE(result.Has(PersonnelKeynodes::concept_employee));
    EXPECT_TRUE(result.Has(head));
    EXPECT_TRUE(result.Has(first));
    EXPECT_TRUE(result.Has(second));
    EXPECT_FALSE(result.Has(wrongPosition));
    EXPECT_FALSE(result.Has(otherSupervisor));
    EXPECT_FALSE(result.Has(partTimer));

    EXPECT_EQ(CountMembership(*m_ctx, result, first), 1u);
    EXPECT_EQ(CountMembership(*m_ctx, result, second), 1u);
}

TEST_F(DepartmentExecutorsAgentTest, ReturnsEmptyResultWithoutEmployees)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const position = GeneratePosition(*m_ctx);
    ScAddr const head = GenerateHead(*m_ctx, department);

    ScAction action = m_ctx->GenerateAction(
        PersonnelKeynodes::action_search_department_executors_cpp);
    action.SetArguments(department, position);

    EXPECT_TRUE(action.InitiateAndWait());
    EXPECT_TRUE(action.IsFinishedSuccessfully());

    ScStructure const result = action.GetResult();
    EXPECT_TRUE(result.Has(PersonnelKeynodes::concept_employee));
    EXPECT_TRUE(result.Has(head));
    // класс сотрудника, руководитель и дуга concept_employee -> руководитель
    EXPECT_EQ(result.GetPower(), 3u);
}

TEST_F(DepartmentExecutorsAgentTest, ExcludesCandidateByAdditionalCondition)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const position = GeneratePosition(*m_ctx);
    ScAddr const head = GenerateHead(*m_ctx, department);

    ScAddr const otherSupervisor = m_ctx->GenerateNode(ScType::ConstNode);
    ScAddr const employee = GenerateEmployee(
        *m_ctx, department, position, otherSupervisor);

    ScAction action = m_ctx->GenerateAction(
        PersonnelKeynodes::action_search_department_executors_cpp);
    action.SetArguments(department, position);

    EXPECT_TRUE(action.InitiateAndWait());
    EXPECT_TRUE(action.IsFinishedSuccessfully());

    ScStructure const result = action.GetResult();
    EXPECT_TRUE(result.Has(PersonnelKeynodes::concept_employee));
    EXPECT_TRUE(result.Has(head));
    EXPECT_FALSE(result.Has(employee));
    // класс сотрудника, руководитель и дуга concept_employee -> руководитель
    EXPECT_EQ(result.GetPower(), 3u);
}

TEST_F(DepartmentExecutorsAgentTest, ReturnsEmptyResultWithoutHead)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const position = GeneratePosition(*m_ctx);

    ScAction action = m_ctx->GenerateAction(
        PersonnelKeynodes::action_search_department_executors_cpp);
    action.SetArguments(department, position);

    EXPECT_TRUE(action.InitiateAndWait());
    EXPECT_TRUE(action.IsFinishedSuccessfully());

    ScStructure const result = action.GetResult();
    EXPECT_TRUE(result.Has(PersonnelKeynodes::concept_employee));
    EXPECT_EQ(result.GetPower(), 1u);
}

TEST_F(DepartmentExecutorsAgentTest, FailsWithoutArguments)
{
    ScAction action = m_ctx->GenerateAction(
        PersonnelKeynodes::action_search_department_executors_cpp);
    action.InitiateAndWait();

    EXPECT_TRUE(action.IsFinishedWithError());
}

TEST_F(DepartmentExecutorsAgentTest, FailsForInvalidDepartmentClass)
{
    ScAddr const organization = m_ctx->GenerateNode(ScType::ConstNode);
    ScAddr const position = GeneratePosition(*m_ctx);

    ScAction action = m_ctx->GenerateAction(
        PersonnelKeynodes::action_search_department_executors_cpp);
    action.SetArguments(organization, position);
    action.InitiateAndWait();

    EXPECT_TRUE(action.IsFinishedWithError());
}

TEST_F(DepartmentExecutorsAgentTest, FailsForInvalidPositionClass)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const organization = m_ctx->GenerateNode(ScType::ConstNode);

    ScAction action = m_ctx->GenerateAction(
        PersonnelKeynodes::action_search_department_executors_cpp);
    action.SetArguments(department, organization);
    action.InitiateAndWait();

    EXPECT_TRUE(action.IsFinishedWithError());
}

TEST_F(DepartmentExecutorsAgentTest, RepeatedRequestReturnsSameResult)
{
    ScAddr const department = GenerateDepartment(*m_ctx);
    ScAddr const position = GeneratePosition(*m_ctx);
    ScAddr const head = GenerateHead(*m_ctx, department);
    ScAddr const employee = GenerateEmployee(
        *m_ctx, department, position, head);

    auto run = [&]() {
        ScAction action = m_ctx->GenerateAction(
            PersonnelKeynodes::action_search_department_executors_cpp);
        action.SetArguments(department, position);
        EXPECT_TRUE(action.InitiateAndWait());
        EXPECT_TRUE(action.IsFinishedSuccessfully());
        return action.GetResult();
    };

    ScStructure const first = run();
    ScStructure const second = run();

    EXPECT_EQ(first.GetPower(), second.GetPower());
    EXPECT_TRUE(first.Has(head));
    EXPECT_TRUE(second.Has(head));
    EXPECT_TRUE(first.Has(employee));
    EXPECT_TRUE(second.Has(employee));
    EXPECT_EQ(CountMembership(*m_ctx, first, employee), 1u);
    EXPECT_EQ(CountMembership(*m_ctx, second, employee), 1u);
}
