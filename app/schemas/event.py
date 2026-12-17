
from datetime import date as Date, time as Time

from pydantic import BaseModel, Field, field_validator, model_validator


class EventCreate(BaseModel):
    title: str = Field(min_length=3)
    description: str = Field(min_length=1)
    category: str = Field(min_length=1)
    date: Date
    start_time: Time
    end_time: Time
    venue: str = Field(min_length=1)
    capacity: int = Field(gt=0)

    @field_validator("title", "description", "category", "venue")
    @classmethod
    def validate_text_fields(cls, value):
        """Reject text fields containing only whitespace."""
        if not value.strip():
            raise ValueError("This field cannot be empty")

        return value.strip()

    @model_validator(mode="after")
    def validate_event_times(self):
        """Ensure the event ends after it starts."""
        if self.end_time <= self.start_time:
            raise ValueError("End time must be later than start time")

        return self


class EventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3)
    description: str | None = Field(default=None, min_length=1)
    category: str | None = Field(default=None, min_length=1)
    date: Date | None = None
    start_time: Time | None = None
    end_time: Time | None = None
    venue: str | None = Field(default=None, min_length=1)
    capacity: int | None = Field(default=None, gt=0)

    @field_validator("title", "description", "category", "venue")
    @classmethod
    def validate_text_fields(cls, value):
        """Reject text fields containing only whitespace."""
        if value is not None:
            if not value.strip():
                raise ValueError("This field cannot be empty")

            return value.strip()

        return value

    @model_validator(mode="after")
    def validate_event_times(self):
        """Check time ordering when both times are supplied."""
        if (
            self.start_time is not None
            and self.end_time is not None
            and self.end_time <= self.start_time
        ):
            raise ValueError("End time must be later than start time")

        return self
