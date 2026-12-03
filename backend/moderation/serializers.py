import keyword
import re
from uuid import uuid4

from django.db import transaction
from rest_framework import serializers

from questions.models import Question, QuestionTopic, TestCase, Topic


IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class ModeratorQuestionSerializer(serializers.ModelSerializer):
    topic_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        write_only=True,
        required=True,
    )
    topics = serializers.SerializerMethodField()
    test_count = serializers.SerializerMethodField()
    public_test_count = serializers.SerializerMethodField()
    hidden_test_count = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = [
            "id", "title", "description", "difficulty", "is_published",
            "source_name", "topics", "topic_ids",
            "test_count", "public_test_count", "hidden_test_count",
        ]
        read_only_fields = ["id", "is_published", "source_name"]

    def get_topics(self, obj):
        return [
            {"id": qt.topic_id, "name": qt.topic.name}
            for qt in obj.question_topics.all()
        ]

    def get_test_count(self, obj):
        return obj.test_cases.count()

    def get_public_test_count(self, obj):
        return obj.test_cases.filter(is_hidden=False).count()

    def get_hidden_test_count(self, obj):
        return obj.test_cases.filter(is_hidden=True).count()

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title cannot be empty.")
        return value

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Description cannot be empty.")
        return value

    def validate_topic_ids(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Choose each topic once.")
        if Topic.objects.filter(id__in=value).count() != len(value):
            raise serializers.ValidationError("Unknown topic ID.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        topic_ids = validated_data.pop("topic_ids")
        question = Question.objects.create(
            **validated_data,
            source_name="CodeGrind",
            source_slug=f"cg-{uuid4().hex}",
            source_url="",
            source_license="Original",
            is_published=False,
        )
        QuestionTopic.objects.bulk_create([
            QuestionTopic(question=question, topic_id=topic_id)
            for topic_id in topic_ids
        ])
        return question

    @transaction.atomic
    def update(self, instance, validated_data):
        topic_ids = validated_data.pop("topic_ids", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if topic_ids is not None:
            instance.question_topics.all().delete()
            QuestionTopic.objects.bulk_create([
                QuestionTopic(question=instance, topic_id=topic_id)
                for topic_id in topic_ids
            ])
        return instance


class ModeratorTestCaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestCase
        fields = [
            "id", "description", "property_name", "input_data",
            "expected_output", "order", "is_hidden",
        ]
        read_only_fields = ["id"]

    def validate_property_name(self, value):
        value = value.strip()
        if not IDENTIFIER.fullmatch(value) or keyword.iskeyword(value):
            raise serializers.ValidationError("Enter a valid Python function name.")
        return value

    def validate_input_data(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Inputs must be a JSON object.")
        if any(
            not IDENTIFIER.fullmatch(key) or keyword.iskeyword(key)
            for key in value.keys()
        ):
            raise serializers.ValidationError("Input keys must be valid Python argument names.")
        return value

    def create(self, validated_data):
        return TestCase.objects.create(source_uuid=uuid4(), **validated_data)
