from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Robot, RobotSettings


def ensure_default_robot(db: Session) -> Robot:
    """Create the default robot metadata & settings rows if absent.

    Does NOT create any fake telemetry, detections, or history records.
    """
    settings = get_settings()
    robot = db.get(Robot, settings.default_robot_id)
    if robot is None:
        robot = Robot(
            id=settings.default_robot_id,
            name="AgriGuardian Prototype",
            hardware_profile=settings.default_hardware_profile,
        )
        db.add(robot)
        db.flush()

    robot_settings = db.get(RobotSettings, robot.id)
    if robot_settings is None:
        robot_settings = RobotSettings(
            robot_id=robot.id,
            operating_mode_config=settings.agriguardian_mode,
            telemetry_retention_days=settings.telemetry_retention_days,
        )
        db.add(robot_settings)
    db.commit()
    db.refresh(robot)
    return robot
