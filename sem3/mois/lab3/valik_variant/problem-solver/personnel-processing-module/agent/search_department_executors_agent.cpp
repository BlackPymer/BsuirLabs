#include "search_department_executors_agent.hpp"

#include <sc-memory/sc_memory.hpp>

#include "keynodes/personnel_keynodes.hpp"

namespace
{
bool IsInstanceOf(
    ScMemoryContext & context,
    ScAddr const & entity,
    ScAddr const & classAddr)
{
    return context.CheckConnector(
        classAddr, entity, ScType::ConstPermPosArc);
}

bool HasRelation(
    ScMemoryContext & context,
    ScAddr const & from,
    ScAddr const & to,
    ScAddr const & relation)
{
    ScIterator5Ptr const iterator = context.CreateIterator5(
        from,
        ScType::ConstCommonArc,
        to,
        ScType::ConstPermPosArc,
        relation);
    return iterator->Next();
}

void AddClassMembership(
    ScMemoryContext & context,
    ScStructure & structure,
    ScAddr const & classAddr,
    ScAddr const & instanceAddr)
{
    ScIterator3Ptr const iterator = context.CreateIterator3(
        classAddr, ScType::ConstPermPosArc, instanceAddr);
    if (iterator->Next())
        structure << iterator->Get(1);
}

}  // namespace

ScAddr SearchDepartmentExecutorsAgent::GetActionClass() const
{
    return PersonnelKeynodes::action_search_department_executors_cpp;
}

ScResult SearchDepartmentExecutorsAgent::DoProgram(ScAction & action)
{
    auto const &[departmentAddr, positionAddr] = action.GetArguments<2>();

    if (!m_context.IsElement(departmentAddr))
    {
        m_logger.Error("Department is not specified");
        return action.FinishWithError();
    }
    if (!m_context.IsElement(positionAddr))
    {
        m_logger.Error("Position is not specified");
        return action.FinishWithError();
    }

    if (!IsInstanceOf(
            m_context, departmentAddr, PersonnelKeynodes::concept_department))
    {
        m_logger.Error("Specified argument is not a department");
        return action.FinishWithError();
    }
    if (!IsInstanceOf(
            m_context, positionAddr, PersonnelKeynodes::concept_position))
    {
        m_logger.Error("Specified argument is not a position");
        return action.FinishWithError();
    }

    m_logger.Debug("Searching department executors");

    ScStructure result = m_context.GenerateStructure();
    result << PersonnelKeynodes::concept_employee;

    ScIterator5Ptr const headsIt = m_context.CreateIterator5(
        ScType::Unknown,
        ScType::ConstCommonArc,
        departmentAddr,
        ScType::ConstPermPosArc,
        PersonnelKeynodes::nrel_is_head_of);

    if (!headsIt->Next())
    {
        m_logger.Debug("Department has no head; empty result");
        action.SetResult(result);
        return action.FinishSuccessfully();
    }

    ScAddr const &headAddr = headsIt->Get(0);
    result << headAddr;
    AddClassMembership(
        m_context, result, PersonnelKeynodes::concept_employee, headAddr);

    ScIterator5Ptr const employeesIt = m_context.CreateIterator5(
        ScType::Unknown,
        ScType::ConstCommonArc,
        departmentAddr,
        ScType::ConstPermPosArc,
        PersonnelKeynodes::nrel_works_in);

    size_t foundCount = 0;
    while (employeesIt->Next())
    {
        ScAddr const &employeeAddr = employeesIt->Get(0);

        // Дополнительное условие 1: только штатные сотрудники.
        if (!IsInstanceOf(
                m_context,
                employeeAddr,
                PersonnelKeynodes::concept_staff_employee))
            continue;

        // Дополнительное условие 2: сотрудник занимает заданную должность.
        if (!HasRelation(
                m_context,
                employeeAddr,
                positionAddr,
                PersonnelKeynodes::nrel_holds_position))
            continue;

        // Дополнительное условие 3: непосредственный руководитель —
        // руководитель подразделения. Это же условие исключает самого
        // руководителя (у него нет nrel_has_supervisor).
        if (!HasRelation(
                m_context,
                employeeAddr,
                headAddr,
                PersonnelKeynodes::nrel_has_supervisor))
            continue;

        if (result.Has(employeeAddr, ScType::ConstPermPosArc))
            continue;

        result << employeeAddr;
        AddClassMembership(
            m_context, result, PersonnelKeynodes::concept_employee, employeeAddr);
        ++foundCount;
    }

    m_logger.Debug("Found", foundCount, "department executors");

    action.SetResult(result);
    return action.FinishSuccessfully();
}
