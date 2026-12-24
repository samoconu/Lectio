import type { Course } from "../api";
import { getCourseColor, parseCourseMeta } from "../utils/academic";
import { IconChevronRight } from "./Icons";

interface SemesterCoursesProps {
  courses: Course[];
  selectedTerm: string;
  onSelectCourse: (courseId: number) => void;
}

export function SemesterCourses({
  courses,
  selectedTerm,
  onSelectCourse,
}: SemesterCoursesProps) {
  const visibleCourses =
    selectedTerm === "All"
      ? courses
      : courses.filter((c) => parseCourseMeta(c).term === selectedTerm);

  return (
    <section className="courses-section">
      <div className="section-bar">
        <h2 className="section-title">
          Courses · {selectedTerm} ({visibleCourses.length})
        </h2>
      </div>

      {visibleCourses.length === 0 ? (
        <div className="panel">
          <div className="empty-state">
            No courses synced yet. Use <strong>Sync Moodle</strong> in the top bar to load your Concordia courses.
          </div>
        </div>
      ) : (
        <div className="course-grid">
          {visibleCourses.map((course) => {
            const meta = parseCourseMeta(course);
            const color = getCourseColor(course.shortname);
            return (
              <button
                key={course.id}
                className="course-tile"
                style={{ borderTop: `3px solid ${color.hex}` }}
                onClick={() => onSelectCourse(course.id)}
              >
                <div className="course-tile-top">
                  <div className="course-code-wrap">
                    <span
                      className="course-chip"
                      style={{ backgroundColor: color.soft, color: color.hex }}
                    >
                      <span className="course-dot" style={{ backgroundColor: color.hex }} />
                      {meta.code}
                    </span>
                    <span className="course-term-tag">
                      {selectedTerm === "All" ? meta.term : meta.section || meta.term}
                    </span>
                  </div>
                  <IconChevronRight size={15} className="course-chevron" />
                </div>

                <div className="course-subtitle" title={course.fullname}>
                  {course.fullname}
                </div>

                <div className="course-metrics tabular">
                  <div className="metric-item">
                    <span className="metric-num">{course.material_count}</span>
                    <span className="metric-lbl">Files</span>
                  </div>
                  <div className="metric-item">
                    <span className="metric-num">{course.deadline_count}</span>
                    <span className="metric-lbl">Due</span>
                  </div>
                  <div className="metric-item">
                    <span className="metric-num">{course.announcement_count}</span>
                    <span className="metric-lbl">Posts</span>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
