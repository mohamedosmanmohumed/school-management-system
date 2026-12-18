import os, django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "school_management.settings")
django.setup()

from core.models import Student, Grade, AssessmentScore

student = Student.objects.first()
print(f"Student: {student}")
grades = Grade.objects.filter(student=student)
for grade in grades:
    print(f"  Grade: {grade.subject.name} - Total Score: {grade.total_score}")
    print(f"    Mid db: {grade.mid_term}, Final db: {grade.final_exam}")
    print(f"    Mid calc: {grade.mid_term_score}, Final calc: {grade.final_exam_score}")
    print(f"    Quizzes: {grade.quizzes}, Assignments: {grade.assignments}, Monthly: {grade.monthly_exams}")
    print(f"    Assessment Total: {grade.assessment_total}")

# Print AssessmentScores for this student
scores = AssessmentScore.objects.filter(student=student)
print("Assessment Scores:")
for score in scores:
    print(f"  {score.assessment.name} ({score.assessment.type}): {score.score} (Max: {score.assessment.max_marks})")
